# Datos y privacidad

La selección original se obtuvo de XFUND v1.0 en español. Incluía 34 documentos de temática académica, con una clasificación exploratoria propia del proyecto. No era una base institucional. Las imágenes y anotaciones, la base maestra curada y los resultados históricos no forman parte de este repositorio.

La demo se construyó con nombres, códigos DMO y correos bajo `.invalid` ficticios. SQLite conserva la estructura de consulta usada por la aplicación. Los registros se marcan como confirmados dentro del ejercicio, pero sin verificación institucional.

El historial local almacena texto, nombres, rutas y resultados. `documentos_originales/` y `Aprobados/` guardan copias de archivos. `.gitignore` excluye esos directorios, bases SQLite locales y las evaluaciones históricas; solo se permite la base demo indicada expresamente. Los archivos ignorados no deben añadirse a la fuerza.

Si tienes autorización para usar otro corpus, configura `DOCUCLASS_MASTER_DB` con una ruta fuera del repositorio. Ejemplo en PowerShell:

```powershell
$env:DOCUCLASS_MASTER_DB = 'C:\datos_privados\referencia.sqlite3'
.\iniciar_docuclass.bat
```

Para volver a la demo, cierra la aplicación y elimina esa variable con `Remove-Item Env:DOCUCLASS_MASTER_DB`. Mantén historiales separados para no mezclar registros de distintas bases. La herramienta funciona localmente; el iniciador solo descarga dependencias y modelos cuando hacen falta.

El código original y los documentos sintéticos creados para este repositorio se publican bajo la licencia MIT, incluida en `LICENSE`. Esta licencia no cubre XFUND ni las herramientas y dependencias externas, que conservan sus propias condiciones.
