# Arquitectura

El programa se mantiene en `app.py`, con funciones separadas para cada etapa y una clase Tkinter que coordina las operaciones. Las reglas están fuera del código, en `knowledge_base.json`.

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

La especificación académica utilizó CommonKADS para separar conocimiento, hechos, inferencia y explicación. `infer` mantiene una memoria de hechos y activa reglas de tipo, marcador y candidatas hasta que no se derivan más hechos; luego resuelve la propuesta con puntuaciones y margen de conflicto. La traza muestra el orden de activación. Es un motor limitado a estas reglas, no un lenguaje de reglas general.

Las imágenes procesadas por Tesseract conservan la caja de la línea OCR que contiene un nombre, apellido, identificador o fecha detectados. Las coordenadas son píxeles de la imagen analizada, con número de página para PDF escaneados. Cuando no se puede ubicar el valor en una línea o el PDF contiene texto extraíble sin OCR, la evidencia posicional queda vacía. La interfaz sigue siendo Tkinter, según el alcance acordado.

El historial se lee sin recalcular asociaciones ni mover documentos aprobados. Los errores esperados de lectura se archivan con el original y quedan pendientes de revisión. La base incluida es de demostración y no verifica expedientes institucionales.
