# Borradores del catálogo

Nada de esta carpeta es el catálogo del proyecto. El catálogo definitivo lo decide el autor y vivirá en `data/es/catalog.json`.

`catalog.borrador.json`: 74 errores en los siete temas, en el formato de `contracts/catalog.schema.json`. Propuesta para que el autor acepte, corrija, fusione o descarte cada entrada.

- Se redactó **sin leer las preguntas de las guías**, a partir de los títulos de los temas y de errores frecuentes conocidos. Así las preguntas de prueba siguen sin haberse mirado, como exige el protocolo de evaluación (`docs/diseno.md`, sección 6). Por lo mismo, puede faltar algún error que las guías sí provocan: eso se detecta con las 20 preguntas de desarrollo.
- Los identificadores (`E001` a `E074`) son provisionales.
- Los valores de `topic` son una propuesta de nombres para el banco: `potencias-raices`, `algebra`, `proporcionalidad`, `ecuaciones-inecuaciones`, `sistemas`, `funcion-lineal-afin`, `funcion-cuadratica`.
- El campo `name` es el texto que el modelo convierte en embedding: conviene que describa lo que hace el estudiante, en una frase, sin fórmulas.
- Las actividades (`activity`) son sugerencias breves; el autor las reescribe a su criterio.

`demo-bank.borrador.json`: 28 preguntas inventadas para la demo pública, cuatro por tema. Las redactó un modelo de lenguaje, no el autor, y no salen de las guías. Cada alternativa incorrecta se construyó aplicando un error del catálogo borrador al enunciado, y su etiqueta (`source: "gold"`) es ese error de construcción, no una revisión docente. Trece alternativas no calzan con ningún error del catálogo y quedan sin etiqueta. La demo copia este archivo tal cual a `demo-artifacts/bank.json`. Con las alternativas tal como las ve un estudiante, el modelo afinado con Eedi coincide con el error de construcción en 10 de 71 alternativas etiquetadas (primer lugar y similitud de al menos 0,32), así que el diagnóstico en vivo de la cara docente sigue siendo débil para respuestas numéricas sueltas.
