# Pre-registro: ¿el agente mejora al buscador afinado? (Eedi, tarea completa)

Escrito y publicado en git antes de correr el experimento. El commit que agrega este archivo es la evidencia de que el diseño no se ajustó después de ver los resultados.

## Pregunta

Dado un distractor elegido, ¿un modelo de lenguaje que elige entre los K primeros candidatos del buscador afinado acierta más que la primera sugerencia del buscador? Si no, la aplicación debería servir el buscador directamente, sin agente.

## Datos

- Preguntas del fold 0 de Eedi según `split.assign_folds` (el mismo corte de `scripts/train.py`), un distractor etiquetado por pregunta elegido con semilla 0: 375 tareas.
- Catálogo completo: 2.587 errores. Las áreas de los errores se votan solo con las preguntas de los folds 1 a 4 (`bench_eedi --fold 0`).
- Etiquetas: las de expertos de Eedi. Se acepta cualquiera de las etiquetas válidas del distractor.

## Buscador

- E5 afinado con los folds 1 a 4 (`scripts/train.py --fold 0 --seed 0`), que nunca vio preguntas del fold 0.
- K = 25, fijado de antemano porque es el corte de las métricas publicadas en `docs/results/README.md`. No hay un conjunto de desarrollo para elegir otro.
- Lista natural: sin insertar la etiqueta correcta. Si no está entre los 25, la tarea cuenta como fallo para todas las variantes.

## Variantes

- **Buscador solo:** su primera sugerencia.
- **v0:** una llamada ve los 25 candidatos en el orden del buscador y elige uno.
- **v1:** un router elige un área y un especialista elige entre los candidatos de esa área.
- **v2:** un loop ve los nombres y puede cargar un área antes de elegir (máximo 4 turnos).

Modelo selector: gpt-6-luna vía Codex CLI, dos repeticiones por tarea.

## Análisis fijado

- **Métrica primaria:** acierto de la tarea completa (la respuesta final es una etiqueta aceptada), sobre todas las tareas.
- **Contraste primario:** v0 contra el buscador solo. Se promedian las repeticiones por pregunta, se aplica una prueba de permutación con cambio de signo por pregunta (20.000 permutaciones) y se calcula un IC95% bootstrap por pregunta.
- **Regla de decisión:** el agente se gana su lugar si v0 supera al buscador solo en al menos 5 puntos y el límite inferior del IC95% es mayor que 0. Si no, se recomienda servir el buscador directamente.
- **Secundarios, sin corrección por comparaciones múltiples:**
  - v1 y v2 contra v0.
  - Casos que el selector corrige (`fixed`) y aciertos que pierde (`broken`).
  - Acierto condicional en las tareas donde la etiqueta está entre los 25.
  - Llamadas, latencia y fallos de conexión por variante.
  - Línea base de búsqueda en las mismas tareas: BM25, E5 sin afinar y E5 afinado (top-1 y recall@25).
- Los fallos de conexión se reportan aparte y no cuentan como respuesta incorrecta.

## Lo que no prueba

- Es inglés y Eedi. No dice nada sobre el catálogo en español ni sobre preguntas PAES.
- Un solo modelo selector y un solo checkpoint.
- Las áreas de los errores que no aparecen en los folds 1 a 4 se asignan por el nombre más parecido. Eso afecta a v1 y v2, no a v0 ni al buscador.
