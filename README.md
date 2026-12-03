# DocuClass

Aplicación de escritorio para clasificar y organizar documentos académicos. Extrae texto de imágenes y PDF, identifica campos mediante expresiones regulares y propone una categoría y una asociación con los registros de una base SQLite. El usuario puede revisar los resultados antes de archivarlos.

El proyecto surgió en la asignatura de Ingeniería de Sistemas Inteligentes de la Universidad Tecnológica de Panamá. Se desarrolló en Python, con un enfoque de procesamiento de lenguaje natural basado en reglas y una interfaz Tkinter.

## Funciones

- Carga individual o por lote de archivos PDF, JPG, JPEG y PNG.
- OCR en español e inglés con Tesseract y lectura directa de PDF con texto mediante pypdf.
- Extracción de nombres, identificadores y fechas.
- Clasificación por reglas almacenadas en `knowledge_base.json`.
- Asociación por identificador o nombre con la base de referencia.
- Detección de duplicados mediante SHA-256 y similitud textual.
- Historial, trazas, revisión y corrección manual de resultados.
- Archivo de documentos confirmados por persona y categoría.

## Instalación en Windows

Requisitos: Python 3.10 o superior con Tkinter, Tesseract OCR 4 o 5 y conexión a internet para la primera instalación de dependencias. Poppler es opcional: se necesita para PDF escaneados, no para imágenes ni para los PDF de texto de la demo.

1. Instala [Tesseract para Windows](https://github.com/UB-Mannheim/tesseract/wiki). Si ya lo tienes, no hace falta reinstalarlo.
2. Descarga o clona el repositorio y abre la carpeta `docuclass` en VS Code.
3. En PowerShell, ejecuta:

```powershell
.\iniciar_docuclass.bat
```

El iniciador crea `.venv`, instala pypdf y comprueba los idiomas de Tesseract. Si faltan, descarga `spa` y `eng` desde el repositorio oficial de modelos `tessdata_fast` a una carpeta local `tessdata`, sin modificar `Program Files`. Si falla la descarga, consulta la [documentación de Tesseract](https://tesseract-ocr.github.io/tessdoc/Data-Files) para instalarlos manualmente. Para PDF escaneados, instala Poppler y agrega el directorio que contiene `pdftoppm.exe` al PATH.

Para iniciar manualmente, si Tesseract y sus idiomas ya están disponibles:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

En Linux o macOS instala Python con Tkinter y Tesseract por los medios de tu sistema, con los modelos `spa` y `eng`; después crea el entorno con `python3 -m venv .venv` y ejecuta `.venv/bin/python -m pip install -r requirements.txt` y `.venv/bin/python app.py`.

## Probar la aplicación

La base de demostración se carga automáticamente. Hay 25 documentos ficticios en `demo/`, cada uno en PNG y PDF. No hace falta editar el código ni descargar XFUND.

1. Pulsa **Agregar documentos** y selecciona un PDF de `demo/documentos_pdf_texto/01_inscripcion_matricula/`.
2. Pulsa **Analizar pendientes** y selecciona el resultado para consultar el texto, los campos y las reglas aplicadas.
3. Confirma una propuesta con asociación válida para comprobar que se crea una copia en `Aprobados/`.
4. Vuelve a cargar el mismo archivo para probar un duplicado exacto. También puedes comparar `INS-003` con `QA-005` para probar documentos similares.

Los PNG permiten comprobar el OCR. Los PDF tienen una capa de texto sintética y no necesitan Poppler. No cargues ambos formatos del mismo documento si quieres evaluar cada vía por separado.

## Pruebas y evaluación

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe evaluar_demo.py --format pdf
.\.venv\Scripts\python.exe evaluar_demo.py --format png
```

`evaluar_demo.py` compara los resultados con `demo/manifest.csv`. El script original `evaluar.py` se conserva para evaluar la selección histórica de XFUND con una base autorizada. Los detalles están en [evaluación](docs/evaluation.md).

## Estructura

```text
docuclass/
├── app.py                    # interfaz y procesamiento
├── knowledge_base.json       # reglas de clasificación
├── evaluar.py                # evaluación histórica de XFUND
├── evaluar_demo.py           # evaluación de los ejemplos públicos
├── iniciar_docuclass.bat
├── preparar_y_ejecutar.ps1
├── requirements.txt
├── datos/                    # base y registros ficticios
├── demo/                     # 25 documentos, PNG y PDF
├── docs/                     # diseño, procedencia y evaluación
├── tests/                    # pruebas automatizadas
└── .github/workflows/         # pruebas en GitHub Actions
```

## Datos y alcance

Durante el desarrollo se utilizó una selección exploratoria de 34 formularios de [XFUND](https://github.com/doc-analysis/XFUND) en español. La distribución pública no contiene esos formularios, anotaciones ni la base maestra original. En su lugar, incluye diez registros y 25 documentos sintéticos marcados como material ficticio. No representan expedientes ni identidades verificadas.

El historial (`docuclass.sqlite3`), los originales y las copias aprobadas se crean localmente. No deben publicarse. Consulta [datos y privacidad](docs/data-and-privacy.md) antes de usar otra base de referencia.

El clasificador trabaja con reglas exploratorias, no con un modelo entrenado de clasificación. Sus propuestas requieren revisión; no es un sistema de autenticación documental. El diseño y las referencias están en [arquitectura](docs/architecture.md) y [fundamentos](docs/research-background.md).

## Autores

- Andrés Soto
- Roger Herman
- Arlin Serrano

Universidad Tecnológica de Panamá, 2026.

## Licencia

El código original y los documentos sintéticos creados para este repositorio se publican bajo la licencia MIT. Consulta el archivo [LICENSE](LICENSE) para ver sus condiciones. XFUND, las dependencias y las demás herramientas externas mantienen sus propias licencias y condiciones; este repositorio no redistribuye el corpus XFUND.
