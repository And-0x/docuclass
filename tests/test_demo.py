from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
from evaluar_demo import DEMO, evaluate, read_csv


class DemoTests(unittest.TestCase):
    def test_base_incluida(self):
        with closing(sqlite3.connect(app.MASTER_DB)) as db:
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        records, error = app.master_records()
        self.assertIsNone(error)
        self.assertEqual(len(records), 10)

    def test_documentos_pdf(self):
        rows = read_csv(DEMO / 'manifest.csv')
        self.assertEqual(len(rows), 25)
        for row in rows:
            with self.subTest(code=row['codigo']):
                result, _ = evaluate(row, 'pdf')
                self.assertEqual(result['categoria_ok'], 1)
                self.assertEqual(result['asociacion_ok'], 1)
                self.assertEqual(result['nombre_ok'], 1)
                self.assertEqual(result['id_ok'], 1)

    def test_periodo_no_es_identificador(self):
        fields = app.extract_fields("Código de estudiante: DMO-0003\nSolicito inclusión en mi matrícula del periodo 2026-II")
        self.assertEqual(fields["identificadores_candidatos"], ["DMO-0003"])

    def test_historial_y_archivo(self):
        rows = read_csv(DEMO / 'manifest.csv')
        path = DEMO / rows[0]['archivo_pdf']
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch.multiple(app, ROOT=root, DB=root/'history.sqlite3',
                                ARCHIVE=root/'originales', APPROVED=root/'Aprobados'):
                first = app.process(path, path.name)
                self.assertTrue(Path(first['source_path']).is_file())
                self.assertEqual(first['association']['persona']['persona_id'], rows[0]['persona_id_esperado'])
                copy = app.copy_approved(first, first['association']['persona'])
                self.assertEqual(Path(copy).read_bytes(), path.read_bytes())
                repeat = app.process(path, path.name)
                self.assertEqual(repeat['duplicate'][2], 'idéntico')
                with closing(sqlite3.connect(app.DB)) as db:
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM documents').fetchone()[0], 2)


if __name__ == '__main__':
    unittest.main()
