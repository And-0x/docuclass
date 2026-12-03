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
| `analyze_file`, `tesseract_image` | Extraer texto y confianza OCR cuando corresponde. |
| `extract_fields` | Identificar nombres, fechas e identificadores etiquetados. |
| `detect_document_type`, `infer` | Proponer tipo, familia y estado según reglas y evidencias. |
| `master_records`, `approved_person`, `associate_person` | Consultar registros y detectar coincidencias o conflictos. |
| `compare_duplicate` | Comparar hash y similitud textual (umbral 0.92). |
| `process`, `init_db`, `archive_original` | Coordinar análisis y guardar resultados. |
| `DocuClassApp` | Presentar resultados y gestionar revisión, corrección y archivo. |

La especificación académica utilizó CommonKADS para separar conocimiento, hechos, inferencia y explicación. La implementación actual adopta ese flujo mediante funciones, reglas de puntuación y trazas, no mediante un motor general de encadenamiento hacia adelante. La interfaz es de escritorio y no una aplicación web. No se almacenan coordenadas de cada campo como evidencia individual.
