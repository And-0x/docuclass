"""Evaluación de la selección privada de XFUND (partición val)."""
import argparse
import app
import csv
import io
import json
import re
import hashlib
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from app import associate_person, compare_duplicate, extract_fields, infer, tesseract_image, normalize


FAMILY_TO_ID = {
    "01_Inscripcion_matricula": "inscripcion_matricula",
    "02_Becas_ayudas": "becas_ayudas",
    "03_Solicitudes_certificados_titulos": "certificados_titulos",
    "04_Otros_tramites_academicos": "otros_tramites",
}


def edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def f1_metrics(gold, predicted, labels):
    rows, f1s, totals = {}, [], {"tp": 0, "fp": 0, "fn": 0}
    for label in labels:
        tp = sum(g == label and p == label for g, p in zip(gold, predicted))
        fp = sum(g != label and p == label for g, p in zip(gold, predicted))
        fn = sum(g == label and p != label for g, p in zip(gold, predicted))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        rows[label] = {"precision": precision, "recall": recall, "f1": f1, "support": tp + fn}
        f1s.append(f1)
        for key, value in (("tp", tp), ("fp", fp), ("fn", fn)):
            totals[key] += value
    return {"macro_f1": sum(f1s) / len(f1s) if f1s else 0, "por_clase": rows, "totales": totals}


def prf(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": fp, "fn": fn}


def main():
    parser = argparse.ArgumentParser(description="Mide OCR y clasificación; asociación y duplicados requieren referencias revisadas.")
    parser.add_argument("zip", help="Ruta a documentos_academicos_preseleccionados.zip")
    parser.add_argument("--output", default="evaluacion_xfund.csv", help="CSV con métricas por documento")
    parser.add_argument("--gold", default=str(Path(__file__).with_name("evaluacion_gold.csv")), help="CSV con campos revisados manualmente")
    parser.add_argument("--pairs", default=str(Path(__file__).with_name("pares_duplicados_gold.csv")), help="CSV con pares de duplicados revisados")
    parser.add_argument("--master-db", type=Path, required=True, help="Base privada compatible con la selección XFUND")
    args = parser.parse_args()
    if not args.master_db.is_file():
        parser.error("No existe la base de referencia indicada.")
    app.MASTER_DB = args.master_db.resolve()
    if not shutil.which("tesseract") and not Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe").exists():
        parser.error("No encuentro Tesseract en PATH; instálalo siguiendo README.md antes de evaluar.")
    archive_path = Path(args.zip)
    with zipfile.ZipFile(archive_path) as archive:
        inventory = list(csv.DictReader(io.StringIO(archive.read("inventario_preseleccion.csv").decode("utf-8-sig")), delimiter=";"))
        labels_by_id = {row["id"]: FAMILY_TO_ID[row["grupo"]] for row in inventory if row["particion_original"] == "val"}
        annotations = json.loads(archive.read("anotaciones_es_val_seleccion.json").decode("utf-8"))
        gt_by_id = {}
        for doc in annotations["documents"]:
            blocks = sorted(doc["document"], key=lambda item: (item["box"][1], item["box"][0]))
            gt_by_id[doc["id"]] = " ".join(block["text"] for block in blocks)

        gold_rows = {}
        if Path(args.gold).exists():
            with open(args.gold, encoding="utf-8-sig", newline="") as stream:
                gold_rows = {row["filename"].strip(): row for row in csv.DictReader(stream) if row.get("filename")}
        rows, gold_labels, predicted_labels, documents = [], [], [], {}
        id_tp = id_fp = id_fn = id_exact = id_reviewed = 0
        association_tp = association_fp = association_fn = association_tn = association_reviewed = 0
        ocr_times, inference_times, rules_times, extraction_times, association_times = [], [], [], [], []
        for doc_id, label in sorted(labels_by_id.items()):
            matches = [name for name in archive.namelist() if name.endswith(doc_id + ".jpg")]
            if not matches or doc_id not in gt_by_id:
                continue
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as image:
                image_bytes = archive.read(matches[0])
                image.write(image_bytes)
                image_path = Path(image.name)
            try:
                ocr_started = time.perf_counter()
                ocr_text, confidence = tesseract_image(image_path)
                ocr_ms = (time.perf_counter() - ocr_started) * 1000
            finally:
                image_path.unlink(missing_ok=True)
            ref = " ".join(gt_by_id[doc_id].casefold().split())
            hyp = " ".join(ocr_text.casefold().split())
            cer = edit_distance(ref, hyp) / max(1, len(ref))
            ref_words, hyp_words = ref.split(), hyp.split()
            wer = edit_distance(ref_words, hyp_words) / max(1, len(ref_words))
            rules_started = time.perf_counter()
            predicted_name, _status, _trace = infer(ocr_text, confidence)
            rules_ms = (time.perf_counter() - rules_started) * 1000
            extraction_started = time.perf_counter()
            fields = extract_fields(ocr_text)
            extraction_ms = (time.perf_counter() - extraction_started) * 1000
            association_started = time.perf_counter()
            association = associate_person(fields)
            association_ms = (time.perf_counter() - association_started) * 1000
            inference_ms = rules_ms + extraction_ms + association_ms
            predicted = None
            # La inferencia devuelve el nombre visible; se traduce con las reglas de la base.
            if predicted_name:
                from app import KB
                predicted = next((c["id"] for c in KB["categories"] if c["name"] == predicted_name), None)
            gold_row = gold_rows.get(doc_id, {})
            if gold_row.get("id_reviewed", "").strip().casefold() in {"1", "true", "si", "sí", "yes"}:
                actual_ids = {re.sub(r"[^a-z0-9]", "", normalize(x)) for x in gold_row.get("actual_ids", "").split("|") if x.strip()}
                predicted_ids = {re.sub(r"[^a-z0-9]", "", normalize(x)) for x in fields["identificadores_candidatos"]}
                id_tp += len(actual_ids & predicted_ids)
                id_fp += len(predicted_ids - actual_ids)
                id_fn += len(actual_ids - predicted_ids)
                id_exact += actual_ids == predicted_ids
                id_reviewed += 1
            if gold_row.get("association_reviewed", "").strip().casefold() in {"1", "true", "si", "sí", "yes"}:
                expected = re.sub(r"[^a-z0-9]", "", normalize(gold_row.get("actual_person_id", "")))
                actual = association.get("persona") or {}
                got = re.sub(r"[^a-z0-9]", "", normalize(actual.get("persona_id", "")))
                association_tp += bool(expected and got == expected)
                association_fp += bool(got and got != expected)
                association_fn += bool(expected and got != expected)
                association_tn += bool(not expected and not got)
                association_reviewed += 1
            ocr_times.append(ocr_ms)
            inference_times.append(inference_ms)
            rules_times.append(rules_ms)
            extraction_times.append(extraction_ms)
            association_times.append(association_ms)
            rows.append({"id": doc_id, "familia_real_inventario": label, "familia_predicha": predicted or "sin_clasificar",
                         "ids_detectados": "|".join(fields["identificadores_candidatos"]), "asociacion": association["estado"],
                         "cer": f"{cer:.6f}", "wer": f"{wer:.6f}", "confianza_ocr": f"{confidence:.2f}",
                         "ocr_ms": f"{ocr_ms:.1f}", "reglas_ms": f"{rules_ms:.2f}",
                         "extraccion_ms": f"{extraction_ms:.2f}", "asociacion_ms": f"{association_ms:.2f}",
                         "motor_total_ms": f"{inference_ms:.2f}",
                         "procesamiento_total_ms": f"{ocr_ms+inference_ms:.2f}"})
            gold_labels.append(label)
            predicted_labels.append(predicted or "sin_clasificar")
            documents[doc_id] = (ocr_text, hashlib.sha256(image_bytes).hexdigest())

    labels = list(FAMILY_TO_ID.values())
    # Predicciones fuera de las cuatro familias cuentan como falso negativo para la clase real.
    metrics = f1_metrics(gold_labels, predicted_labels, labels)
    output = Path(args.output)
    with output.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys() if rows else ["id"])
        writer.writeheader(); writer.writerows(rows)
    cer_values = [float(row["cer"]) for row in rows]
    wer_values = [float(row["wer"]) for row in rows]
    print(f"Documentos evaluados: {len(rows)} (partición val; reglas manuales, sin entrenamiento de modelo)")
    print(f"CER promedio: {sum(cer_values)/len(cer_values):.4f}" if rows else "CER: sin datos")
    print(f"WER promedio: {sum(wer_values)/len(wer_values):.4f}" if rows else "WER: sin datos")
    print(f"Exactitud de clasificación: {sum(g == p for g, p in zip(gold_labels, predicted_labels))}/{len(gold_labels)}" if gold_labels else "Exactitud de clasificación: sin datos")
    print(f"Macro-F1 clasificación: {metrics['macro_f1']:.4f}")
    for label, row in metrics["por_clase"].items():
        print(f"{label}: precision={row['precision']:.3f}, recall={row['recall']:.3f}, F1={row['f1']:.3f}, n={row['support']}")
    print("Matriz de confusión (filas=referencia, columnas=predicción):")
    matrix_labels = labels + (["sin_clasificar"] if "sin_clasificar" in predicted_labels else [])
    print("referencia\\predicción;" + ";".join(matrix_labels))
    for label in labels:
        print(label + ";" + ";".join(str(sum(g == label and p == prediction
                                        for g, p in zip(gold_labels, predicted_labels)))
                                    for prediction in matrix_labels))
    print(f"Detalle CSV: {output.resolve()}")
    if id_reviewed:
        id_metrics = prf(id_tp, id_fp, id_fn)
        print(f"IDs en {id_reviewed} documentos revisados: precision={id_metrics['precision']:.3f}, recall={id_metrics['recall']:.3f}, F1={id_metrics['f1']:.3f}, exactitud de conjunto={id_exact/id_reviewed:.3f}")
    else:
        print("IDs: sin gold revisado; completa evaluacion_gold.csv (id_reviewed=1) para medir precision/recall/F1.")
    if association_reviewed:
        am = prf(association_tp, association_fp, association_fn)
        print(f"Asociación en {association_reviewed} casos revisados: precision={am['precision']:.3f}, recall={am['recall']:.3f}, F1={am['f1']:.3f}, exactitud={(association_tp+association_tn)/association_reviewed:.3f}, asociaciones incorrectas={association_fp}")
    else:
        print("Asociación: sin referencias revisadas; completa association_reviewed y actual_person_id antes de reportar métricas.")
    pair_path = Path(args.pairs)
    duplicate_pairs = []
    if pair_path.exists():
        with pair_path.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                if row.get("revisado", "").strip().casefold() not in {"1", "true", "si", "sí", "yes"}:
                    continue
                a, b = row.get("documento_a", ""), row.get("documento_b", "")
                if a in documents and b in documents:
                    similarity = compare_duplicate(documents[a][1], documents[a][0], documents[b][1], documents[b][0])
                    duplicate_pairs.append((row.get("duplicado", "").strip().casefold() in {"1", "true", "si", "sí", "yes"}, similarity is not None))
    if duplicate_pairs:
        tp = sum(actual and predicted for actual, predicted in duplicate_pairs)
        fp = sum(not actual and predicted for actual, predicted in duplicate_pairs)
        fn = sum(actual and not predicted for actual, predicted in duplicate_pairs)
        dm = prf(tp, fp, fn)
        tn = sum(not actual and not predicted for actual, predicted in duplicate_pairs)
        specificity = tn / (tn + fp) if tn + fp else 0.0
        print(f"Duplicados en {len(duplicate_pairs)} pares revisados: precision={dm['precision']:.3f}, recall={dm['recall']:.3f}, F1={dm['f1']:.3f}, falsos_positivos={fp}, especificidad={specificity:.3f}")
    else:
        print("Duplicados: sin pares gold revisados; completa pares_duplicados_gold.csv antes de reportar precision/recall/F1.")
    if ocr_times:
        ordered = sorted(inference_times)
        p95 = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))]
        print(f"Latencia media: OCR={sum(ocr_times)/len(ocr_times):.1f} ms; reglas={sum(rules_times)/len(rules_times):.2f} ms; extracción={sum(extraction_times)/len(extraction_times):.2f} ms; consulta/asociación={sum(association_times)/len(association_times):.2f} ms; motor total={sum(inference_times)/len(inference_times):.2f} ms; OCR+motor={sum(o+i for o,i in zip(ocr_times,inference_times))/len(ocr_times):.1f} ms; p95 motor={p95:.2f} ms (objetivo de diseño: <1000 ms).")
    print("Límite: sólo 8 imágenes val; familias del inventario son exploratorias y algunas plantillas relacionadas cruzan particiones.")


if __name__ == "__main__":
    main()
