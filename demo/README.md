# Documentos de prueba

Hay 25 solicitudes ficticias, cada una en dos formatos: PNG para OCR y PDF con una capa de texto preparada para extracción directa. Las cuatro primeras carpetas corresponden a las familias del clasificador. La quinta reúne cinco casos especiales y no constituye una clase adicional.

| Carpeta | Casos |
| --- | ---: |
| 01_inscripcion_matricula | 5 |
| 02_becas_ayudas | 5 |
| 03_certificados_titulos | 5 |
| 04_otros_tramites | 5 |
| 05_control_calidad | 5 |

El archivo `manifest.csv` registra las categorías, campos y asociaciones esperadas. QA-001 no tiene identificador; QA-002 no aparece en la base; QA-003 contiene un conflicto de identidad; QA-004 tiene una degradación visual leve y QA-005 es una variante de INS-003.

Los datos y la institución son ficticios. Los documentos no tienen validez oficial ni contienen imágenes de XFUND. Los PDF utilizan una capa de texto preparada a partir de los datos del formulario; no son una transcripción OCR fiel de cada elemento gráfico, por lo que no se emplean como referencia de CER/WER de las imágenes. Véanse las [fuentes](../docs/research-background.md).
