# Evaluación

`evaluar_demo.py` utiliza las funciones de la aplicación y compara el resultado con `demo/manifest.csv`, sin escribir en el historial. Reporta exactitud de categoría, nombre, conjunto de identificadores y asociación; precisión, recall y F1 por clase, una matriz de confusión, métricas de identificadores y dos pares etiquetados de duplicados. El conjunto es sintético y fue ajustado durante su preparación para trabajar con las reglas del prototipo; no es un conjunto independiente de validación. Dos pares tampoco permiten estimar de forma fiable el desempeño de duplicados.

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

## Validación con los datos suministrados

El evaluador privado usa las ocho imágenes de `val` del ZIP original, sus transcripciones anotadas para CER/WER y las familias del inventario. Tras la mejora del motor de reglas se obtuvo CER medio 0.2124, WER medio 0.3242, exactitud de clasificación 4/8 y macro-F1 0.5000. La familia «Otros trámites» obtuvo F1 0.000; sigue siendo un error abierto. El motor completo promedió 14.95 ms en esa ejecución, aparte del OCR. Las métricas pueden variar con los modelos OCR y el equipo. El CSV detallado se genera localmente mediante `evaluar.py` y no se incorpora al repositorio público porque usa el corpus privado.

Las plantillas `evaluacion_gold.csv` y `pares_duplicados_gold.csv` siguen sin anotaciones humanas. Por ello no se atribuyen al corpus privado métricas de precisión de identificadores, asociación o duplicados. Para completar la evaluación, dos revisores deben etiquetar independientemente esos campos y pares, resolver desacuerdos, congelar las reglas y ejecutar `evaluar.py` sobre un conjunto que no haya guiado los ajustes.

CER y WER miden la calidad del texto reconocido; precisión, recall y F1 miden clases, campos y alertas; la matriz de confusión muestra qué familias se mezclan; latencia mide el objetivo temporal del Hito 2. Esta separación sigue el enfoque de evaluación por etapas de la revisión del Hito 1, en particular el estudio de [Nguyen et al. sobre posprocesamiento OCR](https://doi.org/10.1145/3453476) y el trabajo de [Buctuanon et al. sobre clasificación documental basada en reglas](https://doi.org/10.61310/mndjsteect.1034.21).
