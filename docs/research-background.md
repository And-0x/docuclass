# Fundamentos y referencias

La revisión de literatura del proyecto se centró en extracción basada en reglas, normalización de OCR, clasificación, similitud textual y evaluación por etapas. CommonKADS sirvió para organizar las tareas, el conocimiento y los componentes. Se eligieron expresiones regulares y reglas explícitas para poder consultar las evidencias de cada propuesta y ajustarlas sin entrenar un clasificador neuronal.

## Referencias del diseño original

- Chiticariu, L., Li, Y. y Reiss, F. R. (2013). *Rule-based information extraction is dead! Long live rule-based information extraction systems!* [ACL Anthology](https://doi.org/10.18653/v1/D13-1079).
- Nguyen, T. T. H., Jatowt, A., Coustaty, M. y Doucet, A. (2021). *Survey of post-OCR processing approaches.* [ACM Computing Surveys](https://doi.org/10.1145/3453476).
- Ha, H. T. y Horák, A. (2022). *Information extraction from scanned invoice images using text analysis and layout features.* [Signal Processing: Image Communication](https://doi.org/10.1016/j.image.2021.116601).
- Buctuanon et al. (2021). *Incorporating rule-based pattern recognition approach for document structure classification on cloud-based document management system.* [Mindanao Journal of Science and Technology](https://doi.org/10.61310/mndjsteect.1034.21).
- Arroyo et al. (2022). *Key information extraction in purchase documents using deep learning and rule-based corrections.* [ACL Anthology](https://aclanthology.org/2022.pandl-1.2/).
- Kim et al. (2021). *Cleaning dirty books: Post-OCR processing for previously scanned texts.* [ACL Anthology](https://doi.org/10.18653/v1/2021.findings-emnlp.356).
- Niemi et al. (2025). *Automatic (near-) duplicate content document detection in a cancer registry.* [International Journal of Medical Informatics](https://doi.org/10.1016/j.ijmedinf.2025.105799).
- Mifsud et al. (2025). *Receipt information extraction with joint multi-modal transformer and rule-based model.* [Machine Learning and Knowledge Extraction](https://doi.org/10.3390/make7040167).
- Schreiber et al. (2000). *Knowledge Engineering and Management: The CommonKADS Methodology.* MIT Press. [CommonKADS](https://commonkads.org/).

## Corpus y documentos de demostración

- Xu et al. (2022). *XFUND: A Benchmark Dataset for Multilingual Visually Rich Form Understanding.* [Artículo](https://aclanthology.org/2022.findings-acl.253/), [repositorio del dataset](https://github.com/doc-analysis/XFUND). Es la fuente del corpus exploratorio original, no de los archivos sintéticos incluidos aquí.
- [Universidad Tecnológica OTEIMA, solicitudes académicas](https://www.oteima.ac.pa/estudiantes/formularios-para-solicitudes-academicas-2/). Referencia temática para diseñar solicitudes de prueba. No se reproducen sus formularios ni su identidad visual.
- [Universidad Americana, Manual de procedimientos de registros académicos](https://als.uam.edu.pa/descargas/Manual_Procedimeinto_Registros_Academicos.pdf). Referencia de los tipos de trámites académicos.

## Herramientas

- [Tesseract OCR](https://tesseract-ocr.github.io/tessdoc/), [modelos de idioma](https://tesseract-ocr.github.io/tessdoc/Data-Files).
- [pypdf](https://pypdf.readthedocs.io/), [Tkinter](https://docs.python.org/3/library/tkinter.html), [SQLite en Python](https://docs.python.org/3/library/sqlite3.html).
