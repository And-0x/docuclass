# Arquitectura

`app.py` reúne la lectura, extracción, clasificación y revisión. Las palabras clave y sus pesos están en `knowledge_base.json`.

```mermaid
flowchart TD
    A[PDF o imagen] --> B[Extracción de texto u OCR]
    B --> C[Normalización y extracción]
    C --> D[Clasificación por reglas]
    C --> E[Asociación con SQLite]
    K[Base de conocimiento] --> D
    D --> F[Resultados y traza]
    E --> F
    B --> G[Comparación con historial]
    G --> F
    F --> H[Revisión en Tkinter]
    H --> I[Historial y archivo]
```

| Función | Responsabilidad |
| --- | --- |
| `analyze_file`, `tesseract_image` | Extraer texto, confianza OCR y cajas de líneas cuando corresponde. |
| `extract_fields` | Identificar nombres, fechas e identificadores etiquetados. |
| `detect_document_type`, `infer` | Encadenar hechos de tipo, marcador y candidatas; proponer familia y estado. |
| `master_records`, `approved_person`, `associate_person` | Consultar registros y detectar coincidencias o conflictos. |
| `compare_duplicate` | Comparar hash y similitud textual (umbral 0.92). |
| `process`, `init_db`, `archive_original` | Coordinar análisis y guardar resultados. |
| `DocuClassApp` | Presentar resultados y gestionar revisión, corrección y archivo. |

El diseño del Hito 2 separa hechos, conocimiento, inferencia y explicación siguiendo CommonKADS. En el código, `infer` parte del texto reconocido y activa cuatro pasos: tipo documental, marcador de solicitud, categorías candidatas y decisión. La decisión usa los pesos y el margen de conflicto del catálogo. La traza permite ver el orden y los términos encontrados. Este motor resuelve las reglas de DocuClass; no pretende ejecutar cualquier conjunto de reglas.

Tesseract devuelve una caja para cada línea reconocida. Si un campo extraído aparece en una de ellas, DocuClass guarda esa caja y la muestra en píxeles; en un PDF escaneado también guarda la página. Los PDF con texto seleccionable no pasan por Tesseract, así que no tienen esas coordenadas. La interfaz es Tkinter.

Abrir el historial no recalcula asociaciones ni mueve archivos. Si falla la lectura, se guardan el original y el mensaje de error. La base incluida sirve para la demostración; no contiene expedientes institucionales.
