# DocuClass

DocuClass ayuda a ordenar documentos académicos. Lee imágenes y PDF, busca nombres e identificadores y propone una clasificación. Una persona revisa cada resultado antes de confirmarlo.

Es un proyecto de Ingeniería de Sistemas Inteligentes de la Universidad Tecnológica de Panamá. Está hecho en Python con una interfaz Tkinter.

## Funciones

- Carga individual o por lote de archivos PDF, JPG, JPEG y PNG.
- OCR en español e inglés con Tesseract y lectura directa de PDF con texto mediante pypdf.
- Extracción de nombres, identificadores y fechas.
- Clasificación mediante reglas de `knowledge_base.json`. La vista de detalle muestra qué reglas se activaron.
- Asociación por identificador o nombre con la base de referencia.
- Detección de duplicados mediante SHA-256 y similitud textual.
- Historial y corrección manual de categorías e identificadores.
- Archivo de documentos confirmados por persona y categoría.
- Conservación del original y del error cuando no se puede leer un archivo.
- Ubicación de campos en la imagen cuando Tesseract encuentra una línea que los contiene.

## Instalación en Windows

Requisitos: Python 3.10 o superior con Tkinter, Tesseract OCR 4 o 5 y conexión a internet para la primera instalación de dependencias. Poppler es opcional: se necesita para PDF escaneados, no para imágenes ni para los PDF de texto de la demo.

1. Instala [Tesseract para Windows](https://github.com/UB-Mannheim/tesseract/wiki). Si ya lo tienes, no hace falta reinstalarlo.
2. Descarga o clona el repositorio y abre la carpeta `docuclass` en VS Code.
3. En PowerShell, ejecuta:

```powershell
.\iniciar_docuclass.bat
```

El iniciador crea `.venv`, instala pypdf y comprueba los idiomas de Tesseract. Si faltan, descarga `spa` y `eng` en `tessdata/`. Si la descarga falla, instálalos siguiendo la [guía de Tesseract](https://tesseract-ocr.github.io/tessdoc/Data-Files). Para leer PDF escaneados también necesitas Poppler y `pdftoppm.exe` en el PATH.

Para iniciar manualmente, si Tesseract y sus idiomas ya están disponibles:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

En Linux o macOS instala Python con Tkinter y Tesseract por los medios de tu sistema, con los modelos `spa` y `eng`; después crea el entorno con `python3 -m venv .venv` y ejecuta `.venv/bin/python -m pip install -r requirements.txt` y `.venv/bin/python app.py`.

## Probar la aplicación

La aplicación carga una base ficticia al abrirse. En `demo/` hay 25 documentos de prueba, cada uno en PNG y PDF.

1. Pulsa **Agregar documentos** y selecciona un PDF de `demo/documentos_pdf_texto/01_inscripcion_matricula/`.
2. Pulsa **Analizar pendientes**. Selecciona el resultado para ver el texto, los campos, las reglas y, si el OCR las obtuvo, las coordenadas de los campos.
3. Confirma una propuesta con asociación válida para comprobar que se crea una copia en `Aprobados/`.
4. Vuelve a cargar el mismo archivo para probar un duplicado exacto. También puedes comparar `INS-003` con `QA-005` para probar documentos similares.

Los PNG prueban la ruta OCR. Los PDF de la demo tienen texto seleccionable y no necesitan Poppler.

## Pruebas y evaluación

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe evaluar_demo.py --format pdf
.\.venv\Scripts\python.exe evaluar_demo.py --format png
```

`evaluar_demo.py` compara las predicciones con `demo/manifest.csv`. Muestra exactitud, precisión, recall, F1 y matriz de confusión. `evaluar.py` sirve para repetir la prueba con el conjunto privado original, si tienes acceso autorizado. Consulta [evaluación](docs/evaluation.md) para interpretar los resultados.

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

El desarrollo utilizó 34 formularios en español de [XFUND](https://github.com/doc-analysis/XFUND). Esos formularios y la base usada con ellos no están en este repositorio. La versión pública trae diez personas y 25 documentos ficticios para probar el programa.

El historial se guarda en `docuclass.sqlite3`; los archivos quedan en `documentos_originales/` y `Aprobados/`. Son datos locales y están excluidos de Git. Para conectar otra base, consulta [datos y privacidad](docs/data-and-privacy.md).

Las reglas aún son exploratorias. En las ocho imágenes de validación del conjunto original, la clasificación acertó cuatro. Los 25 aciertos de la demo sintética no sustituyen esa prueba. DocuClass no verifica la identidad de una persona ni la validez oficial de un documento. Ver [evaluación](docs/evaluation.md), [arquitectura](docs/architecture.md) y [fuentes](docs/research-background.md).

## Autores

- Andrés Soto
- Roger Herman
- Arlin Serrano

Universidad Tecnológica de Panamá, 2026.

## Licencia

El código original y los documentos sintéticos creados para este repositorio se publican bajo la licencia MIT. Consulta el archivo [LICENSE](LICENSE) para ver sus condiciones. XFUND, las dependencias y las demás herramientas externas mantienen sus propias licencias y condiciones; este repositorio no redistribuye el corpus XFUND.
