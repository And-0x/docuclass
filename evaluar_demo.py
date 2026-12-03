"""Evalúa los ejemplos públicos sin guardar documentos en el historial."""
import argparse
import csv
import hashlib
import time
from pathlib import Path

import app
from evaluar import f1_metrics

ROOT = Path(__file__).resolve().parent
DEMO = ROOT / "demo"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def evaluate(row, format_name):
    path = DEMO / row["archivo_" + format_name]
    started = time.perf_counter()
    text, confidence, engine = app.analyze_file(path, path.name)
    category, status, _ = app.infer(text, confidence)
    fields = app.extract_fields(text)
    association = app.associate_person(fields)
    person = association.get("persona") or {}
    expected_id = row["codigo_estudiante_esperado"]
    expected_name = row["nombre_esperado"]
    expected_person = row["persona_id_esperado"]
    actual_person = person.get("persona_id", "")
    expected_status = row["asociacion_esperada"]
    correct_association = actual_person == expected_person
    if expected_status == "conflicto_nombre_identificador":
        correct_association &= association["estado"].startswith("Conflicto")
    elif expected_status == "sin_coincidencia":
        correct_association &= association["estado"].startswith("Sin coincidencia")
    result = {
        "codigo": row["codigo"], "formato": format_name, "motor": engine,
        "categoria_esperada": row["categoria_esperada"], "categoria": category or "Sin clasificar",
        "categoria_ok": int(category == row["categoria_esperada"]), "estado": status,
        "nombre_ok": int(app.normalize(expected_name) in {app.normalize(n) for n in fields["nombres_candidatos"]}),
        "id_ok": int(set(fields["identificadores_candidatos"]) == ({expected_id} if expected_id else set())),
        "persona_esperada": expected_person, "persona": actual_person,
        "asociacion_ok": int(correct_association), "asociacion": association["estado"],
        "confianza_ocr": round(confidence, 2) if confidence is not None else "",
        "ms": round((time.perf_counter() - started) * 1000, 1),
    }
    return result, (hashlib.sha256(path.read_bytes()).hexdigest(), text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=["pdf", "png"], default="pdf")
    parser.add_argument("--output", type=Path, help="CSV opcional con resultados")
    args = parser.parse_args()
    # La evaluación pública siempre usa los registros incluidos en el repositorio.
    app.MASTER_DB = ROOT / "datos" / "base_de_datos_demo.sqlite3"
    rows, documents = [], {}
    for row in read_csv(DEMO / "manifest.csv"):
        result, documents[row["codigo"]] = evaluate(row, args.format)
        rows.append(result)
        print(f"{row['codigo']}: {result['categoria']} | {result['asociacion']}", flush=True)
    for field in ("categoria_ok", "nombre_ok", "id_ok", "asociacion_ok"):
        print(f"{field}: {sum(r[field] for r in rows)}/{len(rows)}")
    labels = [c["name"] for c in app.KB["categories"]]
    metrics = f1_metrics([r["categoria_esperada"] for r in rows], [r["categoria"] for r in rows], labels)
    print(f"Macro-F1: {metrics['macro_f1']:.3f}")
    for a, b in [("INS-003", "QA-005"), ("INS-001", "INS-001"), ("INS-001", "BEC-001")]:
        ha, ta = documents[a]
        hb, tb = documents[b]
        print(f"Duplicados {a} / {b}: {app.compare_duplicate(ha, ta, hb, tb)}")
    if args.output:
        with args.output.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
