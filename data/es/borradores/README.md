# Borradores del catálogo

Nada de esta carpeta es el catálogo definitivo del proyecto. Un modelo de lenguaje redactó los 74 errores y sus actividades; ninguna persona los escribió ni un docente los revisó. `catalog.borrador.json` sigue siendo un borrador.

`catalog.borrador.json`: 74 errores en los siete temas, en el formato de `contracts/catalog.schema.json`.

- Las preguntas de práctica del navegador se extraen de plantillas aleatorias: el programa calcula la respuesta correcta y los distractores, y asigna etiquetas según los errores aplicados al construirlos.
- Los identificadores (`E001` a `E074`) son provisionales.
- Los valores de `topic` son una propuesta de nombres para el banco: `potencias-raices`, `algebra`, `proporcionalidad`, `ecuaciones-inecuaciones`, `sistemas`, `funcion-lineal-afin`, `funcion-cuadratica`.
- El campo `name` es el texto que el modelo convierte en embedding: conviene que describa lo que hace el estudiante, en una frase, sin fórmulas.
- Las actividades (`activity`) son borradores breves generados por el modelo de lenguaje y no revisados por docentes.
