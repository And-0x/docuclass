"""Pruebas unitarias con registros sintéticos; no requieren datos personales."""

import os
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import app


def demo_records():
    """Devuelve registros ficticios para probar la asociación local."""
    return [
        {
            "persona_id": "demo-001",
            "documento_corpus": "demo-document-001",
            "nombre": "Alex Ejemplo",
            "rol": "estudiante",
            "identificador": "DEMO-1001",
            "clave": "demo1001",
            "tipo_identificador": "dni",
            "asociacion_candidata": True,
            "estado": "confirmado",
            "verificado_institucionalmente": False,
        },
        {
            "persona_id": "demo-002",
            "documento_corpus": "demo-document-002",
            "nombre": "Sam Prueba",
            "rol": "estudiante",
            "identificador": "DEMO-2002",
            "clave": "demo2002",
            "tipo_identificador": "dni",
            "asociacion_candidata": True,
            "estado": "confirmado",
            "verificado_institucionalmente": False,
        },
    ]


def fields(name=None, identifier=None, label="DNI"):
    return {
        "nombres_candidatos": [name] if name else [],
        "identificadores_candidatos": [identifier] if identifier else [],
        "identificadores_por_etiqueta": (
            [{"etiqueta": label, "valor": identifier}] if identifier else []
        ),
    }


class DocuClassCoreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        for key, value in {"ROOT": root, "DB": root / "test.sqlite3",
                           "ARCHIVE": root / "documentos_originales", "APPROVED": root / "Aprobados"}.items():
            patcher = patch.object(app, key, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def resolve_person(self, document_fields, records=None):
        with patch("app.master_records", return_value=(records or demo_records(), None)):
            return app.approved_person(document_fields)

    def test_asociacion_por_nombre_completo(self):
        person, reason = self.resolve_person(fields(name="Ejemplo Alex"))
        self.assertEqual(person["persona_id"], "demo-001")
        self.assertIn("nombre", reason)

    def test_asociacion_por_identificador(self):
        person, reason = self.resolve_person(fields(identifier="DEMO-1001"))
        self.assertEqual(person["persona_id"], "demo-001")
        self.assertIn("identificador", reason)

    def test_nombre_e_identificador_de_la_misma_persona(self):
        person, _ = self.resolve_person(
            fields(name="Alex Ejemplo", identifier="DEMO-1001")
        )
        self.assertEqual(person["persona_id"], "demo-001")

    def test_conflicto_entre_nombre_e_identificador(self):
        person, reason = self.resolve_person(
            fields(name="Alex Ejemplo", identifier="DEMO-2002")
        )
        self.assertIsNone(person)
        self.assertIn("Conflicto", reason)

    def test_nombre_ambiguo(self):
        records = demo_records()
        duplicate = dict(records[0], persona_id="demo-003", documento_corpus="demo-document-003")
        records.append(duplicate)
        person, reason = self.resolve_person(fields(name="Alex Ejemplo"), records)
        self.assertIsNone(person)
        self.assertIn("ambigua", reason)

    def test_base_maestra_excluye_roles_no_asociables(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "reference.sqlite3"
            with closing(sqlite3.connect(database)) as db, db:
                db.execute(
                    """CREATE TABLE curaduria_personas (
                        persona_id TEXT, documento_id TEXT, nombre TEXT, rol TEXT,
                        identificador TEXT, tipo_identificador TEXT, estado TEXT,
                        observaciones TEXT, asociacion_candidata INTEGER
                    )"""
                )
                db.executemany(
                    "INSERT INTO curaduria_personas VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        ("demo-001", "doc-001", "Alex Ejemplo", "estudiante", "DEMO-1001", "dni", "confirmado", "", 1),
                        ("demo-002", "doc-002", "Taylor Ejemplo", "tutor", "DEMO-2002", "dni", "confirmado", "", 1),
                    ],
                )
            with patch("app.MASTER_DB", database):
                records, error = app.master_records()
        self.assertIsNone(error)
        self.assertEqual([record["persona_id"] for record in records], ["demo-001"])

    def test_sin_datos_no_asocia(self):
        person, reason = self.resolve_person(fields())
        self.assertIsNone(person)
        self.assertIn("Sin coincidencia", reason)

    def test_normalizacion_de_acentos_y_mayusculas(self):
        self.assertEqual(app.normalize("  Clasificación DOCUMENTAL  "), "clasificacion documental")

    def test_alerta_de_duplicado_exacta(self):
        result = app.compare_duplicate("hash-1", "texto A", "hash-1", "texto B")
        self.assertEqual(result, (1.0, "idéntico"))

    def test_clasificacion_basada_en_reglas(self):
        category, status, trace = app.infer("Solicitud de beca", 90.0)
        self.assertEqual(category, "Solicitud de beca o ayuda")
        self.assertEqual(status, "Propuesta; verificar")
        self.assertTrue(any("ENCADENAMIENTO: TIPO → MARCADOR → CANDIDATAS → DECISIÓN" in item for item in trace))

    def test_evidencia_posicional_conserva_caja_ocr(self):
        found = app.field_evidence(
            {"nombres_candidatos": ["Ana Pérez"], "apellidos_candidatos": [],
             "identificadores_candidatos": ["AB-1234"], "fechas": []},
            [{"page": 1, "text": "Nombre: Ana Pérez", "box": [10, 20, 150, 18], "confidence": 93.0},
             {"page": 1, "text": "DNI: AB-1234", "box": [10, 45, 120, 18], "confidence": 91.0}],
        )
        self.assertEqual(found["nombres"][0]["box"], [10, 20, 150, 18])
        self.assertEqual(found["identificadores"][0]["value"], "AB-1234")
        longer_only = app.field_evidence(
            {"identificadores_candidatos": ["AB-1234"]},
            [{"page": 1, "text": "DNI: AB-12345", "box": [10, 45, 120, 18], "confidence": 91.0}],
        )
        self.assertNotIn("identificadores", longer_only)

    def test_fallo_ocr_queda_en_historial_con_original(self):
        source = app.ROOT / "malformado.png"
        source.write_bytes(b"no es una imagen")
        with patch("app.analyze_file", side_effect=RuntimeError("Imagen ilegible")):
            result = app.process(source, source.name)
        self.assertEqual(result["status"], "Error de lectura: revisión")
        self.assertTrue(Path(result["source_path"]).is_file())
        with closing(sqlite3.connect(app.DB)) as db:
            row = db.execute("SELECT status,evidence_json,review_status FROM documents").fetchone()
        self.assertEqual(row, ("Error de lectura: revisión", "{}", "Pendiente"))

    def test_evidencia_ocr_se_guarda_con_el_resultado(self):
        source = app.ROOT / "documento.png"
        source.write_bytes(b"imagen de prueba")
        line = {"page": 1, "text": "DNI: AB-1234", "box": [10, 45, 120, 18], "confidence": 91.0}
        with patch("app.analyze_file", return_value=("Solicitud de beca\nDNI: AB-1234", 91.0, "Tesseract", [line])), \
             patch("app.associate_person", return_value={"estado": "Sin coincidencia", "persona": None}):
            result = app.process(source, source.name)
        self.assertEqual(result["evidence"]["identificadores"][0]["box"], line["box"])
        with closing(sqlite3.connect(app.DB)) as db:
            stored = json.loads(db.execute("SELECT evidence_json FROM documents").fetchone()[0])
        self.assertEqual(stored, result["evidence"])

    def test_abrir_historial_no_reasocia_ni_mueve_aprobados(self):
        app.init_db()
        approved = app.APPROVED / "Persona Original" / "Solicitud"
        approved.mkdir(parents=True)
        document = approved / "ejemplo.png"
        document.write_bytes(b"original")
        association = {"estado": "Coincidencia en Base de datos maestra",
                       "persona": {"nombre": "Persona Original", "persona_id": "uno"}}
        with closing(sqlite3.connect(app.DB)) as db, db:
            db.execute("""INSERT INTO documents
                (filename,sha256,category,status,ocr_text,fields_json,trace_json,processed_at,
                 association_status,association_json,review_status,approved_path)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                ("ejemplo.png", "hash", "Solicitud", "Propuesta; verificar", "Nombre: Persona Original",
                 json.dumps({"nombres_candidatos": ["Persona Original"]}), "[]", "2026-01-01",
                 association["estado"], json.dumps(association), "Confirmado", app.relative_project_path(str(document))))

        class Table:
            def get_children(self):
                return ()
            def delete(self, *items):
                pass
            def insert(self, *args, **kwargs):
                return "item-1"

        screen = object.__new__(app.DocuClassApp)
        screen.table = Table()
        screen.results = {}
        with patch("app.associate_person", side_effect=AssertionError("historial recalculado")), \
             patch("app.copy_approved", side_effect=AssertionError("archivo movido")):
            app.DocuClassApp.load_history(screen)
        self.assertTrue(document.is_file())
        self.assertEqual(screen.results["item-1"]["association"], association)

    def test_ruta_relativa_portable(self):
        with tempfile.TemporaryDirectory(dir=app.ROOT) as folder:
            file = Path(folder) / "sample.jpg"
            file.write_bytes(b"synthetic test")
            relative = app.relative_project_path(str(file))
            self.assertEqual(Path(app.project_path(relative)), file.resolve())

    def test_ruta_relativa_no_puede_salir_del_proyecto(self):
        escape = str(Path("..") / "outside.jpg")
        self.assertIsNone(app.project_path(escape))

    @unittest.skipUnless(os.name == "nt", "La ruta histórica de Windows sólo aplica en Windows.")
    def test_ruta_historica_de_documento_archivado(self):
        app.ARCHIVE.mkdir(exist_ok=True)
        file = app.ARCHIVE / "rebase_test.jpg"
        try:
            file.write_bytes(b"synthetic test")
            old_path = r"C:\old_machine\docuclass\documentos_originales\rebase_test.jpg"
            self.assertEqual(Path(app.project_path(old_path)), file)
        finally:
            file.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
