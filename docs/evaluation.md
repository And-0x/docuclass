# Evaluación

`evaluar_demo.py` compara las predicciones con `demo/manifest.csv` sin guardar nada en el historial. Informa aciertos por documento, precisión, recall y F1 por categoría, una matriz de confusión y resultados de dos pares de duplicados. Los documentos de la demo se prepararon junto con las reglas: sirven para comprobar el funcionamiento, pero no para estimar cómo responderá el programa ante formularios nuevos.

```powershell
.\.venv\Scripts\python.exe evaluar_demo.py --format pdf
.\.venv\Scripts\python.exe evaluar_demo.py --format png
```

Para guardar el detalle en CSV, crea una carpeta `resultados` y añade `--output resultados/demo.csv`.

`evaluar.py` trabaja con el ZIP privado original y su base de referencia. Calcula CER y WER para el OCR, métricas de clasificación y tiempos. También puede medir identificadores, asociaciones y duplicados cuando se completan las plantillas `evaluacion_gold.csv` y `pares_duplicados_gold.csv` con respuestas revisadas. Esos datos deben permanecer fuera del repositorio público.

```powershell
.\.venv\Scripts\python.exe evaluar.py C:\datos_privados\documentos_academicos_preseleccionados.zip --master-db C:\datos_privados\base_de_datos_maestra.sqlite3 --gold C:\datos_privados\evaluacion_gold.csv --pairs C:\datos_privados\pares_duplicados_gold.csv
```

La confianza de Tesseract mide el reconocimiento del texto; no indica la probabilidad de que la categoría sea correcta. Las alertas de duplicados requieren revisión.

## Validación con los datos suministrados

En las ocho imágenes de validación del ZIP original, el OCR obtuvo CER medio de 0.2124 y WER medio de 0.3242. La clasificación acertó 4/8, con macro-F1 de 0.5000. «Otros trámites» obtuvo F1 de 0.000. El motor promedió 14.95 ms por documento, sin contar el OCR. Son resultados de esa ejecución y de una muestra pequeña. `evaluar.py` genera el CSV detallado en el equipo donde se corre la prueba.

Las plantillas de campos y duplicados todavía no tienen respuestas revisadas por personas. Por eso no hay cifras de precisión de identificadores, asociaciones o duplicados para el conjunto privado. Para medirlas habrá que etiquetar esos casos, resolver desacuerdos y probar las reglas sobre documentos que no se hayan usado para ajustarlas.

Estas métricas siguen las etapas del sistema: CER y WER para el texto OCR; precisión, recall y F1 para las decisiones; matriz de confusión para ver qué categorías se mezclan; latencia para el objetivo temporal del Hito 2. La elección se apoya en la revisión del Hito 1, entre otros en [Nguyen et al.](https://doi.org/10.1145/3453476) para OCR y [Buctuanon et al.](https://doi.org/10.61310/mndjsteect.1034.21) para clasificación por reglas.
