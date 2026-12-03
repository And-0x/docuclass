# Evaluación

`evaluar_demo.py` utiliza las funciones de la aplicación y compara el resultado con `demo/manifest.csv`, sin escribir en el historial. Reporta exactitud de categoría, nombre, conjunto de identificadores y asociación, además de macro-F1 y ejemplos de duplicados. El conjunto es sintético y fue ajustado durante su preparación para trabajar con las reglas del prototipo; no es un conjunto independiente de validación.

```powershell
.\.venv\Scripts\python.exe evaluar_demo.py --format pdf
.\.venv\Scripts\python.exe evaluar_demo.py --format png
```

Para exportar el detalle, crea una carpeta `resultados` y añade `--output resultados/demo.csv`.

El evaluador original `evaluar.py` requiere el ZIP privado de preselección de XFUND y la base maestra correspondiente. Se conserva la evaluación de la partición val, CER, WER, precisión, recall, F1, duplicados y tiempos. No se incluyen las anotaciones ni las referencias privadas. Los dos CSV gold de la raíz son plantillas vacías que se pueden sustituir localmente por referencias autorizadas, preferiblemente fuera del repositorio.

```powershell
.\.venv\Scripts\python.exe evaluar.py C:\datos_privados\documentos_academicos_preseleccionados.zip --master-db C:\datos_privados\base_de_datos_maestra.sqlite3 --gold C:\datos_privados\evaluacion_gold.csv --pairs C:\datos_privados\pares_duplicados_gold.csv
```

La confianza OCR no es una probabilidad de que la clasificación sea correcta. La comparación de duplicados produce una alerta, no elimina documentos automáticamente. Las métricas de los ejemplos sintéticos no se pueden extrapolar a documentos de otras instituciones.
