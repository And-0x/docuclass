"""Pruebas unitarias con registros sintéticos; no requieren datos personales."""

import os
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
        category, status, _trace = app.infer("Solicitud de beca", 90.0)
        self.assertEqual(category, "Solicitud de beca o ayuda")
        self.assertEqual(status, "Propuesta; verificar")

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
