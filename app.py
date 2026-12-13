from __future__ import annotations

import difflib
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import unicodedata
from datetime import datetime
from contextlib import closing
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from ui_theme import COLORS, apply_theme, row_tags


ROOT = Path(__file__).resolve().parent
KB = json.loads((ROOT / "knowledge_base.json").read_text(encoding="utf-8"))
DB = ROOT / "docuclass.sqlite3"
MASTER_DB = Path(os.environ.get("DOCUCLASS_MASTER_DB", ROOT / "datos" / "base_de_datos_demo.sqlite3")).expanduser().resolve()
ARCHIVE = ROOT / "documentos_originales"
APPROVED = ROOT / "Aprobados"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}


def project_path(value: str | None) -> str | None:
    if not value:
        return None
    path = Path(value)
    if not path.is_absolute():
        resolved = (ROOT / path).resolve()
        return str(resolved) if resolved.is_relative_to(ROOT.resolve()) else None
    for folder in (ARCHIVE.name, APPROVED.name):
        if folder in path.parts:
            candidate = ROOT.joinpath(*path.parts[path.parts.index(folder):])
            if candidate.is_file():
                return str(candidate)
    return str(path)


def relative_project_path(value: str) -> str:
    return str(Path(value).resolve().relative_to(ROOT.resolve()))


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", value).strip()


def init_db() -> None:
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY, filename TEXT NOT NULL, sha256 TEXT NOT NULL,
            category TEXT, status TEXT NOT NULL, ocr_text TEXT NOT NULL,
            ocr_confidence REAL, fields_json TEXT NOT NULL, trace_json TEXT NOT NULL,
            processed_at TEXT NOT NULL, source_path TEXT, document_type TEXT,
            association_status TEXT, association_json TEXT, ocr_ms REAL,
            inference_ms REAL, total_ms REAL, review_status TEXT NOT NULL DEFAULT 'Pendiente',
            corrected_category TEXT, corrected_fields_json TEXT, review_note TEXT,
            duplicate_review_status TEXT NOT NULL DEFAULT 'No aplica', duplicate_json TEXT, kb_version TEXT,
            rules_ms REAL, extraction_ms REAL, association_ms REAL, approved_path TEXT,
            evidence_json TEXT)""")
        present = {row[1] for row in db.execute("PRAGMA table_info(documents)")}
        additions = {
            "source_path": "TEXT", "document_type": "TEXT", "association_status": "TEXT",
            "association_json": "TEXT", "ocr_ms": "REAL", "inference_ms": "REAL", "total_ms": "REAL",
            "review_status": "TEXT NOT NULL DEFAULT 'Pendiente'", "corrected_category": "TEXT",
            "corrected_fields_json": "TEXT", "review_note": "TEXT",
            "duplicate_review_status": "TEXT NOT NULL DEFAULT 'No aplica'", "duplicate_json": "TEXT", "kb_version": "TEXT",
            "rules_ms": "REAL", "extraction_ms": "REAL", "association_ms": "REAL", "approved_path": "TEXT",
            "evidence_json": "TEXT"
        }
        for name, definition in additions.items():
            if name not in present:
                db.execute(f"ALTER TABLE documents ADD COLUMN {name} {definition}")


def tesseract_image(path: Path, with_lines: bool = False):
    configured = os.environ.get("TESSERACT_CMD")
    installed = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    exe = configured if configured and Path(configured).exists() else (str(installed) if installed.exists() else shutil.which("tesseract"))
    if not exe:
        raise RuntimeError("No encuentro Tesseract. Instálalo y agrégalo al PATH; consulta README.md.")
    env = os.environ.copy()
    packaged_data = ROOT / "tessdata"
    if any((packaged_data / f"{lang}.traineddata").exists() for lang in ("spa", "eng")):
        env["TESSDATA_PREFIX"] = str(packaged_data)
    languages = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, check=False, env=env)
    available = set(languages.stdout.splitlines())
    lang = "+".join(code for code in ("spa", "eng") if code in available)
    if not lang:
        raise RuntimeError("Tesseract necesita al menos el modelo spa o eng. Consulta README.md.")
    run = subprocess.run([exe, str(path), "stdout", "-l", lang, "--oem", "3", "--psm", "3", "-c", "tessedit_create_tsv=1"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", check=False, env=env)
    if run.returncode:
        raise RuntimeError(run.stderr.strip() or "Tesseract no pudo procesar la imagen.")
    lines, confidence = {}, []
    for row in run.stdout.splitlines()[1:]:
        cols = row.split("\t", 11)
        if len(cols) == 12 and cols[0] == "5" and cols[11].strip():
            line_key = tuple(cols[1:5])
            line = lines.setdefault(line_key, {"words": [], "boxes": [], "scores": []})
            line["words"].append(cols[11].strip())
            try:
                line["boxes"].append(tuple(int(cols[index]) for index in (6, 7, 8, 9)))
            except ValueError:
                pass
            try:
                score = float(cols[10])
                if score >= 0:
                    confidence.append(score)
                    line["scores"].append(score)
            except ValueError:
                pass
    details = []
    for line in lines.values():
        boxes = line["boxes"]
        if not boxes:
            continue
        left, top = min(box[0] for box in boxes), min(box[1] for box in boxes)
        right = max(box[0] + box[2] for box in boxes)
        bottom = max(box[1] + box[3] for box in boxes)
        details.append({"page": 1, "text": " ".join(line["words"]),
                        "box": [left, top, right - left, bottom - top],
                        "confidence": round(sum(line["scores"]) / len(line["scores"]), 1) if line["scores"] else None})
    text = "\n".join(" ".join(line["words"]) for line in lines.values())
    result = (text, (sum(confidence) / len(confidence) if confidence else 0.0))
    return (*result, details) if with_lines else result


def analyze_file(path: Path, filename: str, data: bytes | None = None, with_lines: bool = False):
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
            source = io.BytesIO(data) if data is not None else str(path)
            pages = PdfReader(source).pages
            text = "\n".join(page.extract_text() or "" for page in pages).strip()
            if text:
                result = (text, None, "Texto PDF")
                return (*result, []) if with_lines else result
        except ImportError:
            pass
        converter = shutil.which("pdftoppm")
        if not converter:
            raise RuntimeError("Para leer este PDF instala pypdf (si tiene texto) o Poppler/pdftoppm (si está escaneado).")
        temp_root = ROOT / "temp_ocr"
        temp_root.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temp_root) as tmp:
            pdf_path = Path(tmp) / "input.pdf"
            pdf_path.write_bytes(data if data is not None else path.read_bytes())
            prefix = Path(tmp) / "page"
            subprocess.run([converter, "-png", "-r", "220", str(pdf_path), str(prefix)],
                           capture_output=True, check=True)
            outputs = sorted(Path(tmp).glob("page-*.png"))
            results = [tesseract_image(page, with_lines=True) for page in outputs]
        details = [dict(line, page=page_number) for page_number, result in enumerate(results, 1) for line in result[2]]
        result = ("\n".join(x[0] for x in results),
                  (sum(x[1] for x in results) / len(results) if results else 0.0), "Tesseract")
        return (*result, details) if with_lines else result
    if suffix not in IMAGE_EXTENSIONS:
        raise RuntimeError(f"Formato no compatible: {suffix or '(sin extensión)'}")
    if data is None:
        text, confidence, details = tesseract_image(path, with_lines=True)
        result = (text, confidence, "Tesseract")
        return (*result, details) if with_lines else result
    temp_root = ROOT / "temp_ocr"
    temp_root.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=suffix, dir=temp_root, delete=False) as temp:
        temp.write(data)
        temp_path = Path(temp.name)
    try:
        text, confidence, details = tesseract_image(temp_path, with_lines=True)
        result = (text, confidence, "Tesseract")
        return (*result, details) if with_lines else result
    finally:
        temp_path.unlink(missing_ok=True)


_identifier_labels = sorted({normalize(label) for label in KB["identifier_labels"]}, key=len, reverse=True)
_identifier_patterns = [re.escape(label).replace(r"\ ", r"\s+") for label in _identifier_labels]
ID_LABEL = re.compile(r"(?<!\w)(?P<label>(" + "|".join(_identifier_patterns) + r"))(?!\w)", re.I)
NEXT_FIELD = re.compile(
    r"(?<!\w)(?:telefono|tel[eé]fono|tel|celular|phone|fecha|date|nombre|name|"
    r"apellido|apellidos|domicilio|direccion|address|correo|email|cp|codigo\s+postal|"
    r"carrera|plan\s+de\s+estudios|turno|grupo|colonia|folio|peri[oó]do|semestre)(?!\w)", re.I)
ID_VALUE = re.compile(r"(?<![a-z0-9])([a-z0-9][a-z0-9./-]{2,18}[a-z0-9]|[a-z0-9]{4,20})(?![a-z0-9])", re.I)
DATE_VALUE = re.compile(r"^\d{1,2}[-/]\d{1,2}[-/]\d{2,4}$|^\d{4}-\d{2}-\d{2}$")
NAME_LABEL = re.compile(
    r"\b(?:nombre\s+(?:completo|del\s+(?:aspirante|alumno|estudiante|solicitante|titular|candidato(?:\s*\(a\))?)|de\s+la\s+persona|y\s+apellidos?(?:\s+del\s+investigador)?)|"
    r"applicant\s+name|student\s+name|full\s+name)(?![A-Za-z])|\bnombre\s*\(\s*s\s*\)|^\s*nombre\s*:", re.I)
NAME_FIELD_END = re.compile(
    r"\b(?:apellido|fecha|tel[eé]fono|celular|dni|nie|nif|c[eé]dula|identificaci[oó]n|domicilio|direcci[oó]n|"
    r"correo|email|expediente|matr[ií]cula|firma|datos\s+generales|primer\s+nombre|segundo\s+nombre|"
    r"segundo|sexo|nacimiento|cargo)\b", re.I)
NAME_INVALID = {"nombre", "apellido", "aspirante", "alumno", "estudiante", "firma", "fecha", "datos", "generales",
                "segundo", "primer", "inicial", "del", "de", "los", "hermanos", "anterior", "legal", "o",
                "paterno", "materno", "apellidos", "nombres", "persona", "cargo", "completo"}


def identifier_after(text: str) -> str | None:
    stop = NEXT_FIELD.search(text)
    id_label = ID_LABEL.search(text)
    positions = [match.start() for match in (stop, id_label) if match]
    if positions:
        text = text[:min(positions)]
    for match in ID_VALUE.finditer(text[:80]):
        value = match.group(1).strip("./-")
        if len(value) >= 4 and any(ch.isdigit() for ch in value) and not DATE_VALUE.fullmatch(value):
            return value.upper()
    return None


def name_after(text: str) -> str | None:
    text = re.sub(r"^\s*\(\s*a\s*\)", "", text, flags=re.I)
    stop = NAME_FIELD_END.search(text)
    if stop:
        text = text[:stop.start()]
    text = re.split(r"\S+@\S+", text, maxsplit=1)[0]
    value = re.sub(r"^[\s:;_.,—–|/\\\[\]()~�-]+|[\s:;_.,—–|/\\\[\]()~�-]+$", "", text).strip()
    words = value.split()
    if not 1 <= len(words) <= 6 or len(value) > 70 or any(ch.isdigit() for ch in value):
        return None
    if len(words) == 1 and len(words[0]) < 3:
        return None
    if not all(re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ.'-]+", word) for word in words):
        return None
    if any(normalize(word).strip(".'-") in NAME_INVALID for word in words):
        return None
    return value


def extract_person_names(raw_lines: list[str]) -> tuple[list[str], list[str]]:
    full, given, surnames = [], [], []
    family_section = False
    for index, raw in enumerate(raw_lines):
        line = normalize(raw)
        if re.search(r"informacion de (?:los )?apoderados|datos de los padres|informacion de la familia", line):
            family_section = True
        if family_section or re.search(r"\b(?:padre|madre|tutor|guardian|funcionario|profesor|institucion)\b", line):
            continue
        if index and normalize(raw_lines[index - 1]).startswith("escuela previa") and line.startswith("nombre:"):
            continue
        next_line = raw_lines[index + 1] if index + 1 < len(raw_lines) else ""

        if "apellido" in line and "nombre" in line:
            tail = raw.split(":", 1)[1] if ":" in raw and not raw.rstrip().endswith(":") else next_line
            candidate = name_after(tail)
            if not candidate and index and not ":" in raw:
                candidate = name_after(raw_lines[index - 1])
            if candidate and len(candidate.split()) >= 2:
                if "nombre y apellido" in line:
                    full.append(candidate)
                    continue
                count = 2 if ("paterno" in line and "materno" in line) or ("primer apellido" in line and "segundo apellido" in line) else 1
                words = candidate.split()
                if len(words) > count:
                    surnames.append(" ".join(words[:count]))
                    given.append(" ".join(words[count:]))
                    continue

        title = re.match(r"^\s*D\.?\s*/\s*D[ªa?]?\.?\s+", raw, re.I)
        if title and re.search(r"\b(?:dni|nie|nif|c[eé]dula)\b", normalize(next_line)):
            candidate = name_after(raw[title.end():])
            if candidate:
                full.append(candidate)

        match = NAME_LABEL.search(raw)
        if match:
            tail = raw[match.end():]
            candidate = name_after(tail)
            if not candidate and not re.search(r"\b(?:apellido|fecha|correo|email|telefono|direcci[oó]n)\b", normalize(next_line)):
                candidate = name_after(next_line)
            if candidate:
                if re.match(r"^\s*nombre\s*:", raw, re.I) or re.match(r"^\s*nombre\s*(?:/\s*vorname|[|\[])", raw, re.I):
                    given.append(candidate)
                else:
                    full.append(candidate)

        for pattern, target in (
            (r"\b(?:1[º°oa]?|primer)\s*apellido\s*:?\s*", surnames),
            (r"\b(?:2[º°oa]?|segundo)\s*apellido\s*:?\s*", surnames),
            (r"\bapellido(?:s|\s*\(s\))?\s*(?:/\s*name)?\s*[:|\[]\s*", surnames),
            (r"^\s*(?:\d+\.\s*)?apellidos?\s*$", surnames),
            (r"\bprimer\s+nombre\s*[:|_]*\s*", given),
            (r"\bsegundo(?:\s+nombre)?\s*[:|_]+\s*", given),
            (r"^\s*(?:\d+\.\s*)?nombres\s*[:|_]*\s*", given),
            (r"^\s*nombre\s*(?:/\s*vorname\s*:|[|\[])\s*", given),
        ):
            label = re.search(pattern, raw, re.I)
            if label:
                candidate = name_after(raw[label.end():]) or name_after(next_line)
                if candidate:
                    if target is surnames and len(candidate.split()) > 3:
                        candidate = candidate.split()[0]
                    target.append(candidate)

        inline_surname = re.search(r"\bapellido\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{3,})\s+primer\s+nombre\b", raw, re.I)
        if inline_surname:
            surnames.append(inline_surname.group(1))

        if not given and re.match(r"^\s*(?:[A-Z]\)\s*)?nombre\s+[A-ZÁÉÍÓÚÜÑ]", raw, re.I):
            label = re.match(r"^\s*(?:[A-Z]\)\s*)?nombre\s+", raw, re.I)
            candidate = name_after(raw[label.end():]) if label else None
            if candidate:
                given.append(candidate)

    given = list(dict.fromkeys(given))
    surnames = list(dict.fromkeys(surnames))
    combined = " ".join([*given[:2], *surnames[:2]]).strip()
    names = full[:1] if full else ([combined] if combined else [])
    return names, surnames[:2]


def extract_fields(text: str) -> dict:
    raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
    lines = [normalize(line) for line in raw_lines]
    identifiers, seen = [], set()
    labels_seen = []
    names, surnames = extract_person_names(raw_lines)
    family_section = False
    for index, line in enumerate(lines):
        if re.search(r"informacion de (?:los )?apoderados|datos de los padres|informacion de la familia", line):
            family_section = True
        if family_section:
            continue
        for match in ID_LABEL.finditer(line):
            if re.search(r"\b(?:padre|madre|tutor|guardian|apoderado)\b", line[match.end():]):
                continue
            label = match.group("label").strip(" .")
            labels_seen.append(label)
            value = identifier_after(line[match.end():])
            if value is None and index + 1 < len(lines):
                next_line = lines[index + 1]
                if re.fullmatch(r"[\W_]*[a-z0-9][a-z0-9./-]{3,19}[\W_]*", next_line, re.I):
                    value = identifier_after(next_line)
                elif "carnet de identidad" in line:
                    first = re.match(r"[\W_]*([a-z0-9][a-z0-9./-]{3,19})\b", next_line, re.I)
                    if first:
                        value = first.group(1).upper()
            if value and (label.casefold(), value) not in seen:
                identifiers.append({"etiqueta": label.upper(), "valor": value})
                seen.add((label.casefold(), value))

    date_pattern = re.compile(r"\b(?:\d{1,2}[/-]\d{1,2}[/-](?:\d{2}|\d{4})|\d{4}-\d{2}-\d{2})\b")
    dates = list(dict.fromkeys(date_pattern.findall(text)))[:10]
    state = ("Detectado" if identifiers else
             "Etiqueta presente, valor no detectado" if labels_seen else
             "No detectado; el documento puede no incluir identificador")
    return {"identificadores_candidatos": list(dict.fromkeys(item["valor"] for item in identifiers)),
            "identificadores_por_etiqueta": identifiers,
            "estado_identificador": state, "fechas": dates,
            "nombres_candidatos": names[:5], "apellidos_candidatos": surnames}


def field_evidence(fields: dict, ocr_lines: list[dict]) -> dict:
    """Conserva la línea y caja OCR que sustenta cada valor extraído, si existe."""
    evidence = {}
    for key, values in (("nombres", fields.get("nombres_candidatos", [])),
                        ("apellidos", fields.get("apellidos_candidatos", [])),
                        ("identificadores", fields.get("identificadores_candidatos", [])),
                        ("fechas", fields.get("fechas", []))):
        matches = []
        for value in values:
            for line in ocr_lines:
                line_text = normalize(line["text"])
                value_text = normalize(value)
                if key == "identificadores":
                    parts = re.findall(r"[a-z0-9]+", value_text)
                    pattern = r"(?<![a-z0-9])" + r"[^a-z0-9]*".join(map(re.escape, parts)) + r"(?![a-z0-9])"
                    found = bool(parts and re.search(pattern, line_text))
                elif key in {"nombres", "apellidos"}:
                    found = len(value_text.split()) >= 2 and set(value_text.split()) <= set(line_text.split())
                else:
                    found = value_text in line_text
                if found:
                    matches.append({"value": value, **line})
                    break
        if matches:
            evidence[key] = matches
    return evidence


def detect_document_type(text: str) -> tuple[str | None, str, list[str]]:
    clean = normalize(text)
    matches = []
    trace = []
    for rule in KB.get("document_types", []):
        hits = [term for term in rule["keywords"] if normalize(term) in clean]
        if hits:
            matches.append((rule, hits))
    specific = [(rule, hits) for rule, hits in matches if rule["id"] != "solicitud"]
    if len(specific) == 1:
        rule, hits = specific[0]
        trace.append(f"REGLA TIPO-{rule['id'].upper()}: coincidencia con {', '.join(hits)}; validación: {rule['validation']}.")
        return rule["name"], "Propuesta; verificar", trace
    if len(specific) > 1:
        trace.append("REGLA TIPO-AMBIGUO: coinciden reglas de más de un tipo emitido; requiere revisión humana.")
        return None, "Ambiguo: revisión humana", trace
    request = next(((rule, hits) for rule, hits in matches if rule["id"] == "solicitud"), None)
    if request:
        rule, hits = request
        trace.append(f"REGLA TIPO-SOLICITUD: coincidencia con {', '.join(hits)}; validación: {rule['validation']}.")
        return rule["name"], "Propuesta; verificar", trace
    return None, "Evidencia insuficiente", ["REGLA TIPO-NO-IDENTIFICADO: no hay un marcador documental suficiente."]


def master_records(include_names: bool = False) -> tuple[list[dict], str | None]:
    if not MASTER_DB.is_file():
        return [], "No está disponible la Base de datos maestra incluida con la aplicación."
    try:
        uri = MASTER_DB.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            rows = db.execute("""SELECT persona_id,documento_id,nombre,rol,identificador,tipo_identificador,
                estado,observaciones,asociacion_candidata FROM curaduria_personas
                WHERE estado IN ('confirmado','corregido')""").fetchall()
        results = []
        for person_id, document_id, name, role, identifier, id_type, status, note, candidate in rows:
            if not include_names and (not candidate or not identifier or not id_type):
                continue
            role_key = normalize(role).replace("_", " ")
            note_key = normalize(note or "")
            if any(word in role_key for word in ("padre", "madre", "tutor", "apoderado", "guardian", "parental", "representante", "familiar", "responsable pago", "empresa", "vendedor")):
                continue
            if "padre/tutor" in note_key or "no del solicitante" in note_key:
                continue
            results.append({"persona_id": person_id, "documento_corpus": document_id, "nombre": name,
                            "rol": role, "identificador": identifier,
                            "clave": re.sub(r"[^a-z0-9]", "", normalize(identifier or "")),
                            "tipo_identificador": normalize(id_type or ""), "asociacion_candidata": bool(candidate), "estado": status,
                            "verificado_institucionalmente": False})
        return results, None
    except (sqlite3.Error, KeyError) as exc:
        return [], f"No se pudo consultar la Base de datos maestra: {exc}"


def identifier_types_compatible(label: str, master_type: str) -> bool:
    label_key = normalize(label)
    families = {
        "dni": {"dni", "dni o nie", "dni_o_nie", "nie", "nif", "cedula identidad", "cedula_identidad",
                "carnet identidad", "carnet_identidad", "numero identificacion", "numero_identificacion"},
        "nie": {"dni", "dni o nie", "dni_o_nie", "nie", "nif", "cedula identidad", "cedula_identidad",
                "carnet identidad", "carnet_identidad", "numero identificacion", "numero_identificacion"},
        "nif": {"nif", "dni", "dni_o_nie", "numero identificacion", "numero_identificacion"},
        "cedula": {"cedula identidad", "cedula_identidad", "carnet identidad", "carnet_identidad",
                   "dni", "dni_o_nie", "numero identificacion", "numero_identificacion"},
        "carnet": {"carnet identidad", "carnet_identidad", "cedula identidad", "cedula_identidad",
                   "dni", "dni_o_nie"},
        "pasaporte": {"pasaporte", "passport", "dni_o_nie"},
        "passport": {"pasaporte", "passport", "dni_o_nie"},
        "curp": {"curp"},
        "matricula": {"matricula", "numero estudiante", "numero_estudiante", "numero control", "numero_control"},
        "codigo de estudiante": {"demo_id", "matricula", "numero estudiante", "numero_estudiante", "numero control", "numero_control"},
        "numero de estudiante": {"matricula", "numero estudiante", "numero_estudiante", "numero control", "numero_control"},
        "numero de control": {"matricula", "numero estudiante", "numero_estudiante", "numero control", "numero_control"},
    }
    accepted = next((values for key, values in families.items() if key in label_key), None)
    return master_type in accepted if accepted is not None else master_type not in {"numero_estudiante", "numero_control", "matricula"}


def associate_person(fields: dict) -> dict:
    row, reason = approved_person(fields)
    if not row:
        return {"estado": reason, "persona": None}
    return {"estado": "Coincidencia en Base de datos maestra", "fundamento": reason, "persona": {
        "persona_id": row["persona_id"], "documento_corpus": row["documento_corpus"],
        "identificador": row["identificador"], "tipo_identificador": row["tipo_identificador"],
        "nombre": row["nombre"], "rol": row["rol"], "expediente": None,
        "verificado_institucionalmente": False}}


def approved_person(fields: dict) -> tuple[dict | None, str]:
    records, error = master_records(include_names=True)
    if error:
        return None, error
    candidate_ids = {re.sub(r"[^a-z0-9]", "", normalize(value)): value
                     for value in fields.get("identificadores_candidatos", [])}
    labels = {re.sub(r"[^a-z0-9]", "", normalize(item["valor"])): item.get("etiqueta", "")
              for item in fields.get("identificadores_por_etiqueta", [])}
    id_matches = {row["persona_id"]: row for row in records
                  if row["asociacion_candidata"] and row["clave"] in candidate_ids
                  and identifier_types_compatible(labels.get(row["clave"], "Revisión humana"), row["tipo_identificador"])}
    name_keys = {tuple(sorted(normalize(name).split())) for name in fields.get("nombres_candidatos", [])
                 if len(name.split()) >= 2}
    name_matches = {row["persona_id"]: row for row in records
                    if tuple(sorted(normalize(row["nombre"] or "").split())) in name_keys}
    if len(id_matches) > 1 or len(name_matches) > 1:
        return None, "Coincidencia ambigua: varias personas comparten el dato detectado."
    if id_matches and name_matches and set(id_matches) != set(name_matches):
        return None, "Conflicto: el identificador y el nombre apuntan a personas distintas."
    matched = id_matches or name_matches
    if not matched:
        return None, "Sin coincidencia en Base de datos maestra"
    row = next(iter(matched.values()))
    if name_matches and candidate_ids and row["clave"] and row["clave"] not in candidate_ids:
        return None, "Conflicto: el identificador leído difiere del registro con ese nombre."
    if id_matches:
        return row, "identificador exacto y tipo compatible"
    if row["clave"] and row["clave"] in candidate_ids:
        return row, "nombre completo e identificador exactos; tipo de ID no confirmado"
    return row, "nombre completo único; identidad pendiente de verificación"


def copy_approved(item: dict, person: dict) -> str:
    previous = item.get("approved_path")
    source = Path(previous) if previous and Path(previous).is_file() else Path(item["source_path"])
    if not source.is_file():
        raise FileNotFoundError("No se encontró el documento original archivado.")
    folder_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", person["nombre"]).strip(" .")
    category = item.get("corrected_category") or item.get("category") or item.get("document_type") or "Sin clasificar"
    category_folder = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", category).strip(" .")
    if not folder_name or not category_folder:
        raise ValueError("El nombre o la clasificación no permiten crear una carpeta.")
    destination_folder = APPROVED / folder_name / category_folder
    if previous and source.resolve().parent == destination_folder.resolve():
        return str(source)
    destination_folder.mkdir(parents=True, exist_ok=True)
    filename = Path(item["filename"]).name
    target = destination_folder / filename
    suffix = 0
    while target.exists():
        suffix += 1
        target = destination_folder / f"{Path(filename).stem}_{item['id']}_{suffix}{Path(filename).suffix}"
    if previous and source == Path(previous):
        if source.is_symlink() or not source.resolve().is_relative_to(APPROVED.resolve()):
            raise OSError("La copia anterior no está dentro de Aprobados.")
        shutil.move(str(source), str(target))
        if not any(source.parent.iterdir()):
            source.parent.rmdir()
    else:
        shutil.copy2(source, target)
    return str(target)


def compare_duplicate(new_hash: str, new_text: str, old_hash: str, old_text: str) -> tuple[float, str] | None:
    if new_hash == old_hash:
        return 1.0, "idéntico"
    if not new_text.strip() or not old_text.strip():
        return None
    similarity = difflib.SequenceMatcher(None, normalize(new_text), normalize(old_text)).ratio()
    return (similarity, "posible casi duplicado") if similarity >= KB["duplicate_threshold"] else None


def archive_original(path: Path, filename: str, data: bytes | None, digest: str) -> str:
    content = data if data is not None else path.read_bytes()
    suffix = Path(filename).suffix.lower() or ".bin"
    ARCHIVE.mkdir(exist_ok=True)
    destination = ARCHIVE / f"{digest}{suffix}"
    if not destination.exists():
        destination.write_bytes(content)
    return str(destination)


def infer(text: str, confidence: float | None) -> tuple[str | None, str, list[str]]:
    """Encadena hechos de OCR, tipo, marcador y candidatas hasta resolver una propuesta."""
    facts = {"text": text, "clean": normalize(text), "confidence": confidence}
    fired = []

    def type_rule():
        facts["doc_type"], facts["type_status"], facts["type_trace"] = detect_document_type(facts["text"])

    def marker_rule():
        facts["is_request"] = (facts["doc_type"] == "Solicitud" or
                               any(normalize(marker) in facts["clean"] for marker in KB["document_markers"]))

    def candidate_rule():
        scores = []
        for category in KB["categories"]:
            hits = [word for word in category["keywords"] if normalize(word) in facts["clean"]]
            score = len(hits) * category["weight"]
            if score:
                scores.append((score, category["name"], hits, category["id"]))
        facts["scores"] = sorted(scores, reverse=True)

    def decision_rule():
        facts["decision"] = _decide_from_facts(facts, fired + ["DECISIÓN"])

    rules = (
        ("TIPO", {"text"}, type_rule),
        ("MARCADOR", {"doc_type"}, marker_rule),
        ("CANDIDATAS", {"clean"}, candidate_rule),
        ("DECISIÓN", {"doc_type", "is_request", "scores"}, decision_rule),
    )
    while True:
        activated = False
        for rule_id, required, action in rules:
            if rule_id not in fired and required <= facts.keys():
                action()
                fired.append(rule_id)
                activated = True
        if not activated:
            break
    return facts["decision"]


def _decide_from_facts(facts: dict, fired: list[str]) -> tuple[str | None, str, list[str]]:
    doc_type, type_status, type_trace = facts["doc_type"], facts["type_status"], facts["type_trace"]
    is_request, scores = facts["is_request"], facts["scores"]
    confidence = facts["confidence"]
    chain = "ENCADENAMIENTO: " + " → ".join(fired) + "."
    if type_status == "Ambiguo: revisión humana":
        return None, type_status, ["HECHOS: OCR produjo texto; normalización aplicada.", *type_trace, chain]
    if doc_type in {"Constancia", "Comprobante"}:
        if confidence is not None and confidence < KB["ocr_review_confidence"]:
            return doc_type, "Revisión por baja confianza OCR", ["HECHOS: OCR produjo texto; normalización aplicada.", *type_trace, chain,
                f"REGLA OCR-REVISION: confianza media {confidence:.1f}% por debajo de {KB['ocr_review_confidence']:.0f}%."]
        return doc_type, type_status, ["HECHOS: OCR produjo texto; normalización aplicada.", *type_trace, chain,
            f"REGLA TIPO-ACEPTAR: se propone {doc_type}; requiere revisión por falta de ejemplos institucionales validados."]
    trace = ["HECHOS: OCR produjo texto; normalización de mayúsculas, tildes y espacios aplicada.", *type_trace, chain]
    if is_request:
        trace.append("HECHO: se encontró un marcador de solicitud/formulario.")
    if scores:
        categories_by_id = {item["id"]: item for item in KB["categories"]}
        trace.extend(f"REGLA {item[3]}: coincide con {', '.join(item[2])} (puntuación {item[0]:g}); fuente: {categories_by_id[item[3]].get('source', 'no especificada')}; validación: {categories_by_id[item[3]].get('validation', 'pendiente')}." for item in scores)
    if confidence is not None and confidence < KB["ocr_review_confidence"]:
        trace.append(f"REGLA OCR-REVISION: confianza media {confidence:.1f}% por debajo de {KB['ocr_review_confidence']:.0f}%.")
        return (scores[0][1] if scores else None), "Revisión por baja confianza OCR", trace
    if not is_request:
        trace.append("REGLA TIPO-REVISION: no se confirmó que sea una solicitud; el corpus no respalda clasificar constancias/comprobantes emitidos.")
        return (scores[0][1] if scores else None), "Revisión: evidencia insuficiente", trace
    if not scores:
        trace.append("REGLA SIN-COINCIDENCIA: no hay evidencia suficiente para una familia del inventario.")
        return None, "Revisión: evidencia insuficiente", trace
    if len(scores) > 1 and scores[0][0] - scores[1][0] < KB["review_margin"]:
        trace.append("REGLA CONFLICTO: las dos familias principales tienen puntuaciones cercanas; requiere revisión humana.")
        return scores[0][1], "Ambiguo: revisión humana", trace
    trace.append(f"REGLA ACEPTAR: se propone {scores[0][1]} por coincidencia de términos; no equivale a certeza estadística.")
    return scores[0][1], "Propuesta; verificar", trace


def process(path: Path, filename: str, data: bytes | None = None) -> dict:
    started = time.perf_counter()
    init_db()
    content = data if data is not None else path.read_bytes()
    content_hash = hashlib.sha256(content).hexdigest()
    source_path = archive_original(path, filename, content, content_hash)
    ocr_started = time.perf_counter()
    ocr_error = None
    try:
        text, confidence, engine, ocr_lines = analyze_file(path, filename, content, with_lines=True)
    except Exception as exc:
        ocr_error = f"{type(exc).__name__}: {exc}"
        text, confidence, engine, ocr_lines = "", None, "Lectura fallida", []
    ocr_ms = (time.perf_counter() - ocr_started) * 1000
    inference_started = time.perf_counter()
    if ocr_error:
        category, status, trace = None, "Error de lectura: revisión", [f"ERROR DE LECTURA: {ocr_error}"]
    else:
        category, status, trace = infer(text, confidence)
    rules_ms = (time.perf_counter() - inference_started) * 1000
    extraction_started = time.perf_counter()
    fields = extract_fields(text)
    document_type = detect_document_type(text)[0] if not ocr_error else None
    evidence = field_evidence(fields, ocr_lines)
    extraction_ms = (time.perf_counter() - extraction_started) * 1000
    association_started = time.perf_counter()
    association = associate_person(fields) if not ocr_error else {"estado": "No evaluada: error de lectura", "persona": None}
    association_ms = (time.perf_counter() - association_started) * 1000
    inference_ms = rules_ms + extraction_ms + association_ms
    trace.insert(0, f"PROCESAMIENTO: {engine}; OCR {ocr_ms:.0f} ms; reglas y extracción {inference_ms:.1f} ms; total {time.perf_counter() - started:.2f} s.")
    trace.insert(1, f"BASE DE CONOCIMIENTO: versión {KB.get('version', 'sin versión')}; catálogo local knowledge_base.json.")
    if fields["identificadores_por_etiqueta"]:
        trace.append("EXTRACCIÓN ID: valor asociado a etiqueta explícita: " + ", ".join(
            f"{item['etiqueta']}={item['valor']}" for item in fields["identificadores_por_etiqueta"]))
    elif fields["estado_identificador"].startswith("Etiqueta"):
        trace.append("REGLA ID-SIN-VALOR: se encontró etiqueta de identificación, pero no un valor junto a ella; el campo queda pendiente.")
    else:
        trace.append("REGLA ID-OPCIONAL: no se encontró identificador etiquetado; se deja vacío y no se infiere desde teléfonos, fechas u otros números.")
    if fields["nombres_candidatos"]:
        trace.append("EXTRACCIÓN NOMBRE: candidato junto a una etiqueta de nombre: " + ", ".join(fields["nombres_candidatos"]))
    else:
        trace.append("EXTRACCIÓN NOMBRE: no se encontró un nombre con etiqueta y valor legibles.")
    if fields["apellidos_candidatos"]:
        trace.append("EXTRACCIÓN APELLIDOS: " + ", ".join(fields["apellidos_candidatos"]))
    trace.append(f"REGLA ASOCIACIÓN: {association['estado']}.")
    if association.get("persona"):
        person = association["persona"]
        trace.append(f"EVIDENCIA DE ASOCIACIÓN: {association['fundamento']} con {person['nombre']} ({person['rol']}) en {person['documento_corpus']}; Base de datos maestra de prueba, sin verificación institucional.")
    duplicate = None
    with closing(sqlite3.connect(DB)) as db, db:
        old = db.execute("SELECT filename, sha256, ocr_text FROM documents ORDER BY (sha256 = ?) DESC, id DESC", (content_hash,)).fetchall()
        for old_name, old_hash, old_text in old:
            comparison = compare_duplicate(content_hash, text, old_hash, old_text)
            if comparison:
                duplicate = (old_name, comparison[0], comparison[1])
                break
        if duplicate:
            trace.append(f"REGLA DUPLICADO: {duplicate[2]} frente a {duplicate[0]} (similitud {duplicate[1]:.3f}); no se elimina ningún archivo.")
        cursor = db.execute("""INSERT INTO documents
            (filename,sha256,category,status,ocr_text,ocr_confidence,fields_json,trace_json,processed_at,
             source_path,document_type,association_status,association_json,ocr_ms,inference_ms,total_ms,review_status,duplicate_review_status,duplicate_json,kb_version,rules_ms,extraction_ms,association_ms,evidence_json)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (filename, content_hash, category, status, text, confidence,
             json.dumps(fields, ensure_ascii=False), json.dumps(trace, ensure_ascii=False), datetime.now().isoformat(timespec="seconds"),
             relative_project_path(source_path), document_type, association["estado"], json.dumps(association, ensure_ascii=False),
             ocr_ms, inference_ms, (time.perf_counter() - started) * 1000, "Pendiente",
             "Pendiente" if duplicate else "No aplica", json.dumps(duplicate, ensure_ascii=False) if duplicate else None,
             KB.get("version", "sin versión"), rules_ms, extraction_ms, association_ms,
             json.dumps(evidence, ensure_ascii=False)))
        document_id = cursor.lastrowid
    return {"id": document_id, "filename": filename, "category": category or "Sin clasificar", "document_type": document_type,
            "status": status, "confidence": confidence, "text": text, "fields": fields, "trace": trace,
            "duplicate": duplicate, "association": association, "source_path": source_path,
            "evidence": evidence, "error": ocr_error,
            "review_status": "Pendiente", "duplicate_review_status": "Pendiente" if duplicate else "No aplica",
            "ocr_ms": ocr_ms, "inference_ms": inference_ms, "rules_ms": rules_ms,
            "extraction_ms": extraction_ms, "association_ms": association_ms}


class DocuClassApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("DocuClass | Documentos académicos")
        self.geometry("1200x780")
        family = apply_theme(self)
        self.minsize(960, 680)
        header = ttk.Frame(self, padding=(24, 14, 24, 10))
        header.pack(fill="x")
        heading = ttk.Frame(header)
        heading.pack(fill="x", pady=(0, 8))
        ttk.Label(heading, text="DocuClass", style="Title.TLabel").pack(side="left")
        ttk.Label(heading, text="Documentos académicos  /  Clasificación y revisión",
                  style="Muted.TLabel").pack(side="left", padx=20)
        bar = ttk.Frame(header)
        bar.pack(fill="x")
        ttk.Button(bar, text="Agregar documentos…", command=self.load).pack(side="left")
        self.analyze_button = ttk.Button(bar, text="Analizar pendientes", command=self.analyze,
                                        style="Primary.TButton", state="disabled")
        self.analyze_button.pack(side="left", padx=8)
        ttk.Button(bar, text="Eliminar historial y base local…", command=self.clear_history,
                   style="Danger.TButton").pack(side="right")
        ttk.Label(header, text="1. Agrega documentos   →   2. Analiza   →   3. Revisa las propuestas",
                  style="Muted.TLabel").pack(anchor="w", pady=(8, 0))
        records, master_error = master_records()
        master_status = (f"Base de datos maestra: {len(records)} candidatos (no institucional)" if records else
                         "Base de datos maestra no disponible" if master_error else "Sin candidatos asociables")
        self.msg = tk.StringVar(value=master_status)
        status = ttk.Label(self, textvariable=self.msg, style="Muted.TLabel", padding=(24, 10))
        status.pack(side="bottom", fill="x")
        status.bind("<Configure>", lambda event: status.configure(wraplength=max(1, event.width - 48)))
        panes = ttk.Panedwindow(self, orient="vertical")
        panes.pack(fill="both", expand=True, padx=24)
        documents = ttk.Frame(panes, style="Panel.TFrame", padding=14)
        panes.add(documents, weight=3)
        ttk.Label(documents, text="Documentos", style="Section.TLabel").pack(anchor="w", pady=(0, 10))
        actions = ttk.Frame(documents, style="Panel.TFrame")
        actions.pack(fill="x", pady=(0, 12))
        self.action_buttons = []
        for title, handler in [("Confirmar propuesta", self.confirm_result), ("Corregir categoría", self.correct_category),
                               ("Corregir identificador", self.correct_identifier), ("Revisar duplicado", self.review_duplicate),
                               ("Abrir original", self.open_original)]:
            button = ttk.Button(actions, text=title, command=handler, state="disabled",
                                style="Success.TButton" if handler == self.confirm_result else "TButton")
            button.pack(side="left", padx=(0, 6))
            self.action_buttons.append(button)
        columns = ("archivo", "tipo", "familia", "estado", "asociacion", "revision", "ocr", "duplicado")
        table_frame = ttk.Frame(documents, style="Panel.TFrame")
        table_frame.pack(fill="both", expand=True)
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings", height=6)
        for col, label, width in [("archivo", "Archivo", 260), ("tipo", "Tipo", 110),
                                  ("familia", "Clasificación", 210), ("estado", "Estado", 200),
                                  ("asociacion", "Asociación", 260), ("revision", "Revisión", 110),
                                  ("ocr", "OCR", 120), ("duplicado", "Duplicado", 210)]:
            self.table.heading(col, text=label)
            self.table.column(col, width=width, minwidth=90, stretch=False, anchor="w")
        self.table.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(table_frame, orient="horizontal", command=self.table.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        self.table.configure(yscrollcommand=scrollbar.set, xscrollcommand=horizontal.set)
        self.table.tag_configure("even", background=COLORS["surface"])
        self.table.tag_configure("odd", background=COLORS["panel"])
        for state in ("success", "warning", "error"):
            self.table.tag_configure(state, foreground=COLORS[state])
        self.table.bind("<<TreeviewSelect>>", self.show_selected)
        details = ttk.Frame(panes, style="Panel.TFrame", padding=14)
        panes.add(details, weight=2)
        ttk.Label(details, text="Detalle del documento", style="Section.TLabel").pack(anchor="w")
        ttk.Label(details, text="Datos extraídos, evidencias y traza de inferencia",
                  style="Hint.TLabel").pack(anchor="w", pady=(3, 10))
        detail_frame = ttk.Frame(details, style="Panel.TFrame")
        detail_frame.pack(fill="both", expand=True)
        self.detail = tk.Text(detail_frame, height=9, wrap="word", font=(family, 10),
                              background=COLORS["surface"], foreground=COLORS["text"],
                              relief="flat", borderwidth=0, padx=16, pady=12,
                              highlightthickness=1, highlightbackground=COLORS["border"],
                              highlightcolor=COLORS["hover"], spacing1=3, spacing3=4)
        self.detail.pack(side="left", fill="both", expand=True)
        detail_scroll = ttk.Scrollbar(detail_frame, orient="vertical", command=self.detail.yview)
        detail_scroll.pack(side="right", fill="y")
        self.detail.configure(yscrollcommand=detail_scroll.set)
        self.detail.tag_configure("title", font=(family, 12, "bold"), spacing3=12)
        self.detail.tag_configure("section", font=(family, 11, "bold"), foreground=COLORS["text"],
                                  spacing1=14, spacing3=8)
        self.detail.tag_configure("label", foreground=COLORS["muted"])
        self.detail.tag_configure("trace", foreground=COLORS["muted"], lmargin1=8, lmargin2=20)
        self.detail.tag_configure("ocr", font="TkFixedFont")
        for state in ("success", "warning", "error"):
            self.detail.tag_configure(state, foreground=COLORS[state])
        self.results = {}
        self.pending = {}
        self.load_history()
        self.show_selected()

    def load(self):
        paths = filedialog.askopenfilenames(title="Agregar documentos PDF, JPG o PNG",
                                            filetypes=[("PDF, JPG y PNG", "*.pdf *.jpg *.jpeg *.png")])
        if not paths:
            return
        added = 0
        for filename in paths:
            source = Path(filename)
            if source.suffix.lower() not in {".pdf", ".jpg", ".jpeg", ".png"}:
                continue
            if source in self.pending.values():
                continue
            iid = self.table.insert("", "0", values=(source.name, "—", "—", "Pendiente de análisis", "—", "—", "—", "—"))
            self.pending[iid] = source
            added += 1
        for index, iid in enumerate(self.table.get_children()):
            self.table.item(iid, tags=row_tags(self.results.get(iid), index))
        self.analyze_button.configure(state="normal" if self.pending else "disabled")
        self.msg.set(f"{len(self.pending)} documento(s) pendientes de análisis")
        if added:
            iid = next(reversed(self.pending))
            self.table.selection_set(iid)
            self.table.see(iid)
            self.show_selected()

    def analyze(self):
        if not self.pending:
            return
        self.analyze_button.configure(state="disabled")
        errors, done = [], 0
        total = len(self.pending)
        for iid, source in list(self.pending.items()):
            try:
                self.msg.set(f"Analizando {source.name} ({done + len(errors) + 1}/{total})…")
                self.update_idletasks()
                result = process(source, source.name)
                result["display_name"] = source.name
                self.results[iid] = result
                del self.pending[iid]
                self.update_row(iid, result)
                if result.get("error"):
                    errors.append(f"{source.name}: {result['error']}")
                else:
                    done += 1
            except Exception as exc:
                errors.append(f"{source.name}: {exc}")
                self.table.set(iid, "estado", "Error al analizar")
        self.msg.set(f"Analizados: {done}. Fallidos: {len(errors)}. Pendientes: {len(self.pending)}.")
        self.analyze_button.configure(state="normal" if self.pending else "disabled")
        if errors:
            messagebox.showwarning("Algunos archivos no se procesaron", "\n".join(errors[:8]))

    def selected(self):
        selection = self.table.selection()
        return (selection[0], self.results[selection[0]]) if selection and selection[0] in self.results else (None, None)

    def update_row(self, iid, item):
        duplicate_status = item.get("duplicate_review_status", "No aplica")
        duplicate = item["duplicate"]
        duplicate_label = f"{duplicate[2]} ({duplicate[1]:.2f}) / {duplicate_status}" if duplicate else "Sin alerta"
        self.table.item(iid, values=(item["display_name"], item["document_type"] or "Sin identificar",
            item.get("corrected_category") or item["category"], item["status"], item["association"]["estado"],
            item["review_status"], f"{item['confidence']:.1f}%" if item["confidence"] is not None else "No disponible", duplicate_label),
            tags=row_tags(item, self.table.index(iid)))
        self.show_selected()

    def confirm_result(self):
        iid, item = self.selected()
        if not item:
            messagebox.showinfo("Revisión", "Selecciona un documento primero.")
            return
        if item.get("error"):
            messagebox.showwarning("Lectura pendiente", "El documento no se pudo leer. Revisa el original antes de confirmar una clasificación.")
            return
        if item.get("review_status") == "Confirmado":
            messagebox.showinfo("Revisión", "Este documento ya está confirmado.")
            return
        fields = item.get("corrected_fields") or item["fields"]
        association = associate_person(fields)
        person = association.get("persona")
        match_reason = association.get("fundamento", association["estado"])
        if association != item["association"]:
            item["trace"].append(f"REVISIÓN DE ASOCIACIÓN AL CONFIRMAR: {association['estado']}.")
        approved_path = item.get("approved_path")
        if person:
            try:
                approved_path = copy_approved(item, person)
            except (OSError, ValueError) as exc:
                messagebox.showerror("No se pudo archivar el aprobado", str(exc))
                return
        with closing(sqlite3.connect(DB)) as db, db:
            db.execute("""UPDATE documents SET review_status='Confirmado', review_note=?, approved_path=?,
                       association_status=?, association_json=?, trace_json=? WHERE id=?""",
                       ("Propuesta confirmada por el operador. " + match_reason,
                        relative_project_path(approved_path) if approved_path else None,
                        association["estado"], json.dumps(association, ensure_ascii=False),
                        json.dumps(item["trace"], ensure_ascii=False), item["id"]))
        item["association"] = association
        item["review_status"] = "Confirmado"
        item["review_note"] = "Propuesta confirmada por el operador. " + match_reason
        item["approved_path"] = approved_path
        self.update_row(iid, item)
        self.msg.set(f"Aprobado: {approved_path}" if approved_path else f"Confirmado sin carpeta Aprobados: {match_reason}")

    def clear_history(self):
        if not messagebox.askyesno("Eliminar historial", "Se borrarán los resultados analizados, la base local de resultados y los originales de documentos_originales. La Base de datos maestra y los documentos de Aprobados se conservarán. ¿Continuar?", parent=self):
            return
        if not messagebox.askyesno("Confirmación final", "Esta eliminación no se puede deshacer. ¿Confirmas que deseas borrar el historial y la base local de resultados?", parent=self):
            return
        try:
            if ARCHIVE.exists() and (ARCHIVE.is_symlink() or ARCHIVE.resolve().parent != ROOT.resolve()):
                raise OSError("La carpeta de originales no está dentro de la aplicación.")
            DB.unlink(missing_ok=True)
            if ARCHIVE.exists():
                shutil.rmtree(ARCHIVE)
        except OSError as exc:
            messagebox.showerror("No se completó la eliminación", str(exc), parent=self)
            return
        self.results.clear()
        self.pending.clear()
        self.table.delete(*self.table.get_children())
        self.detail.delete("1.0", "end")
        self.analyze_button.configure(state="disabled")
        for button in self.action_buttons:
            button.configure(state="disabled")
        self.msg.set("Historial y base local de resultados eliminados. La base maestra y Aprobados se conservaron.")

    def correct_category(self):
        iid, item = self.selected()
        if not item:
            messagebox.showinfo("Revisión", "Selecciona un documento primero.")
            return
        choices = [x["name"] for x in KB["categories"]] + [x["name"] for x in KB.get("document_types", [])]
        dialog = tk.Toplevel(self)
        dialog.title("Corregir clasificación")
        dialog.transient(self)
        dialog.resizable(False, False)
        ttk.Label(dialog, text="Clasificación del documento",
                  style="DialogTitle.TLabel").pack(anchor="w", padx=24, pady=(24, 8))
        ttk.Label(dialog, text="Selecciona la clasificación correcta:", style="Muted.TLabel").pack(anchor="w", padx=24, pady=(0, 8))
        choice = tk.StringVar()
        picker = ttk.Combobox(dialog, textvariable=choice, values=choices, state="readonly", width=42)
        picker.pack(padx=24, pady=(0, 20))
        current = item.get("corrected_category") or item["category"]
        if current in choices:
            picker.set(current)
        selected = []

        def accept():
            if choice.get() in choices:
                selected.append(choice.get())
                dialog.destroy()

        buttons = ttk.Frame(dialog)
        buttons.pack(pady=(0, 16))
        accept_button = ttk.Button(buttons, text="Aceptar", command=accept,
                                   style="Primary.TButton",
                                   state="normal" if current in choices else "disabled")
        accept_button.pack(side="left", padx=6)
        ttk.Button(buttons, text="Cancelar", command=dialog.destroy).pack(side="left", padx=6)
        picker.bind("<<ComboboxSelected>>", lambda _event: accept_button.configure(state="normal"))
        dialog.bind("<Return>", lambda _event: accept())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.grab_set()
        picker.focus_set()
        self.wait_window(dialog)
        if not selected:
            return
        valid = selected[0]
        approved_path = item.get("approved_path")
        if approved_path:
            person, _ = approved_person(item.get("corrected_fields") or item["fields"])
            if person:
                try:
                    approved_path = copy_approved({**item, "corrected_category": valid}, person)
                except (OSError, ValueError) as exc:
                    messagebox.showerror("Documento aprobado", str(exc))
                    return
        with closing(sqlite3.connect(DB)) as db, db:
            db.execute("UPDATE documents SET corrected_category=?,review_status='Corregido',review_note=?,approved_path=? WHERE id=?",
                       (valid, "Clasificación corregida por el operador",
                        relative_project_path(approved_path) if approved_path else None, item["id"]))
        item["corrected_category"] = valid
        item["approved_path"] = approved_path
        item["review_status"] = "Corregido"
        item["review_note"] = "Clasificación corregida por el operador"
        self.update_row(iid, item)

    def correct_identifier(self):
        iid, item = self.selected()
        if not item:
            messagebox.showinfo("Revisión", "Selecciona un documento primero.")
            return
        current = ", ".join((item.get("corrected_fields") or item["fields"]).get("identificadores_candidatos", []))
        value = simpledialog.askstring("Corregir identificador", "Identificadores separados por coma. Déjalo vacío si el documento no tiene.", initialvalue=current, parent=self)
        if value is None:
            return
        identifiers = list(dict.fromkeys(x.strip() for x in value.split(",") if x.strip()))
        corrected = dict(item["fields"])
        corrected["identificadores_candidatos"] = identifiers
        corrected["identificadores_por_etiqueta"] = [{"etiqueta": "Revisión humana", "valor": x} for x in identifiers]
        corrected["estado_identificador"] = "Corregido por revisión humana" if identifiers else "Confirmado sin identificador"
        association = associate_person(corrected)
        old_approved = item.get("approved_path")
        if old_approved:
            approved_file = Path(old_approved)
            if (approved_file.is_symlink() or not approved_file.resolve().is_relative_to(APPROVED.resolve())
                    or len(approved_file.resolve().relative_to(APPROVED.resolve()).parts) != 3):
                messagebox.showerror("Documento aprobado", "La ruta del documento aprobado no pertenece a Aprobados.")
                return
            try:
                approved_file.unlink(missing_ok=True)
                if approved_file.parent.exists() and not any(approved_file.parent.iterdir()):
                    approved_file.parent.rmdir()
            except OSError as exc:
                messagebox.showerror("Documento aprobado", f"No se pudo retirar la copia aprobada: {exc}")
                return
        with closing(sqlite3.connect(DB)) as db, db:
            db.execute("""UPDATE documents SET corrected_fields_json=?,association_status=?,association_json=?,
                review_status='Corregido',review_note=?,approved_path=NULL WHERE id=?""",
                (json.dumps(corrected, ensure_ascii=False), association["estado"], json.dumps(association, ensure_ascii=False),
                 "Identificador corregido por el operador", item["id"]))
        item["corrected_fields"] = corrected
        item["association"] = association
        item["review_status"] = "Corregido"
        item["review_note"] = "Identificador corregido por el operador"
        item["approved_path"] = None
        self.update_row(iid, item)

    def review_duplicate(self):
        iid, item = self.selected()
        if not item:
            messagebox.showinfo("Duplicados", "Selecciona un documento primero.")
            return
        if not item["duplicate"]:
            messagebox.showinfo("Duplicados", "No hay alerta de duplicado para este documento.")
            return
        confirmed = messagebox.askyesno("Revisar duplicado", f"¿Confirmas la alerta frente a {item['duplicate'][0]}?")
        status = "Confirmado" if confirmed else "Descartado"
        with closing(sqlite3.connect(DB)) as db, db:
            db.execute("UPDATE documents SET duplicate_review_status=? WHERE id=?", (status, item["id"]))
        item["duplicate_review_status"] = status
        self.update_row(iid, item)

    def open_original(self):
        _iid, item = self.selected()
        if not item:
            messagebox.showinfo("Documento", "Selecciona un documento primero.")
            return
        try:
            if not item.get("source_path") or not Path(item["source_path"]).exists():
                raise FileNotFoundError("No se conservó el original archivado para este registro histórico.")
            if os.name == "nt":
                os.startfile(item["source_path"])
            else:
                import sys
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", item["source_path"]])
        except Exception as exc:
            messagebox.showerror("Documento original", str(exc))

    def show_selected(self, _event=None):
        selection = self.table.selection()
        selected_id = selection[0] if selection else None
        item = self.results.get(selected_id)
        for button in self.action_buttons:
            button.configure(state="normal" if item else "disabled")
        if item and not item.get("duplicate"):
            self.action_buttons[3].configure(state="disabled")
        if item and (not item.get("source_path") or not Path(item["source_path"]).exists()):
            self.action_buttons[4].configure(state="disabled")
        if item and item.get("error"):
            for button in self.action_buttons[:4]:
                button.configure(state="disabled")
        if selected_id in self.pending:
            self.detail.delete("1.0", "end")
            self.detail.insert("1.0", f"Archivo: {self.pending[selected_id].name}\nEstado: pendiente de análisis. Pulsa «Analizar pendientes» para obtener el resultado.")
            self.detail.tag_add("title", "1.0", "1.end")
            self.detail.tag_add("warning", "2.0", "2.end")
            return
        if not item:
            self.detail.delete("1.0", "end")
            self.detail.insert("1.0", "Selecciona un documento", "title")
            self.detail.insert("end", "\nAgrega archivos PDF, JPG o PNG y analiza los pendientes para revisar sus resultados.", "trace")
            return
        fields = item.get("corrected_fields") or item["fields"]
        identifiers = ", ".join(fields.get("identificadores_candidatos", [])) or "No detectado"
        names = ", ".join(fields.get("nombres_candidatos", [])) or "No detectado"
        surnames = ", ".join(fields.get("apellidos_candidatos", [])) or "No detectados"
        dates = ", ".join(fields.get("fechas", [])) or "No detectada"
        association = item["association"]
        person = association.get("persona") or {}
        person_text = (f"{person.get('nombre', '')} — {person.get('rol', 'persona')}; Base de datos maestra, documento {person.get('documento_corpus', '')}"
                       if person else association.get("estado", "No evaluada"))
        duplicate = item.get("duplicate")
        duplicate_text = (f"Posible coincidencia con {duplicate[0]} (similitud {duplicate[1]:.2f}); "
                          f"revisión: {item.get('duplicate_review_status', 'Pendiente')}" if duplicate else "Sin alerta")
        parts = [f"Archivo: {item['display_name']}", f"Tipo documental: {item['document_type'] or 'Sin identificar'}",
                 f"Clasificación propuesta: {item['category']}", f"Estado: {item['status']}",
                 f"Revisión: {item['review_status']}", f"Nombre candidato: {names}", f"Apellidos candidatos: {surnames}",
                 f"Identificador: {identifiers}",
                 f"Fecha: {dates}", f"Persona asociada: {person_text}", f"Duplicado: {duplicate_text}"]
        if item.get("approved_path"):
            parts.append(f"Documento aprobado: {item['approved_path']}")
        if item.get("corrected_category"):
            parts.append(f"Clasificación revisada: {item['corrected_category']}")
        parts.extend(["", "Por qué y cómo se obtuvo este resultado:"])
        parts.extend("• " + line for line in item["trace"])
        if item.get("evidence"):
            parts.extend(["", "Evidencia posicional OCR (x, y, ancho, alto en píxeles):"])
            for field, matches in item["evidence"].items():
                for match in matches:
                    parts.append(f"• {field}: {match['value']} — página {match['page']}, caja {match['box']}; línea: {match['text']}")
        parts.extend(["", "Texto OCR:", item["text"][:12000]])
        self.detail.delete("1.0", "end")
        # Conserva el texto original; las etiquetas sólo cambian su presentación.
        section = "summary"
        headings = {"Por qué y cómo se obtuvo este resultado:",
                    "Evidencia posicional OCR (x, y, ancho, alto en píxeles):", "Texto OCR:"}
        for index, part in enumerate(parts):
            start = self.detail.index("end-1c")
            tag = ""
            if section == "ocr":
                tag = "ocr"
            elif part in headings:
                tag = "section"
                section = "ocr" if part == "Texto OCR:" else "trace"
            elif index == 0:
                tag = "title"
            elif section == "trace":
                tag = "trace"
            self.detail.insert("end", part, tag)
            if section == "summary" and index > 0 and ":" in part:
                self.detail.tag_add("label", start, f"{start}+{part.index(':') + 1}c")
                if part.startswith(("Estado:", "Revisión:")):
                    state = "error" if item.get("error") else "success" if item["review_status"] == "Confirmado" else "warning"
                    self.detail.tag_add(state, f"{start}+{part.index(':') + 1}c", "end-1c")
            if index < len(parts) - 1:
                self.detail.insert("end", "\n")

    def load_history(self):
        self.table.delete(*self.table.get_children())
        self.results.clear()
        with closing(sqlite3.connect(DB)) as db, db:
            rows = db.execute("""SELECT id,filename,category,status,ocr_text,ocr_confidence,fields_json,trace_json,
                source_path,document_type,association_status,association_json,review_status,corrected_category,
                corrected_fields_json,duplicate_review_status,duplicate_json,kb_version,approved_path,evidence_json
                FROM documents ORDER BY id DESC LIMIT 500""").fetchall()
        for row in rows:
            (document_id, filename, category, status, text, confidence, fields_json, trace_json,
             source_path, document_type, association_status, association_json, review_status,
             corrected_category, corrected_fields_json, duplicate_review_status, duplicate_json, kb_version, approved_path, evidence_json) = row
            source_path = project_path(source_path)
            approved_path = project_path(approved_path)
            try:
                duplicate = json.loads(duplicate_json) if duplicate_json else None
                if duplicate:
                    duplicate = tuple(duplicate)
            except (TypeError, json.JSONDecodeError):
                duplicate = None
            try:
                fields = json.loads(fields_json or "{}")
                trace = json.loads(trace_json or "[]")
                corrected_fields = json.loads(corrected_fields_json) if corrected_fields_json else None
                association = json.loads(association_json) if association_json else {"estado": association_status or "No evaluada", "persona": None}
                evidence = json.loads(evidence_json) if evidence_json else {}
            except json.JSONDecodeError:
                fields, trace, corrected_fields = {}, [], None
                association = {"estado": association_status or "No evaluada", "persona": None}
                evidence = {}
            result = {"id": document_id, "filename": filename, "display_name": filename,
                      "category": category or "Sin clasificar", "document_type": document_type,
                      "status": status or "Revisión", "confidence": confidence, "text": text or "",
                      "fields": fields, "trace": trace, "duplicate": duplicate, "association": association,
                      "evidence": evidence, "error": status if (status or "").startswith("Error de lectura") else None,
                      "source_path": source_path, "review_status": review_status or "Pendiente",
                      "corrected_category": corrected_category, "corrected_fields": corrected_fields,
                      "duplicate_review_status": duplicate_review_status or "No aplica", "kb_version": kb_version,
                      "approved_path": approved_path}
            duplicate_label = (f"{duplicate[2]} ({duplicate[1]:.2f}) / {result['duplicate_review_status']}"
                               if duplicate else "Sin alerta")
            iid = self.table.insert("", "end", values=(filename, document_type or "Sin identificar",
                corrected_category or category or "Sin clasificar", status or "Revisión", association.get("estado", "No evaluada"),
                review_status or "Pendiente", f"{confidence:.1f}%" if confidence is not None else "No disponible", duplicate_label),
                tags=row_tags(result, len(self.results)))
            self.results[iid] = result

if __name__ == "__main__":
    init_db()
    DocuClassApp().mainloop()
