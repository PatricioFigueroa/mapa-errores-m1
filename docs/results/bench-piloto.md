# Benchmark piloto: una llamada, router con especialistas, loop con skills

Fecha: 2026-12-05. Harness: `ml/src/mapa_errores/bench.py` (Eedi: `bench_eedi.py`). Informe de comparación: `compare.py` de [anthropics/single-agent-loop-kit](https://github.com/anthropics/single-agent-loop-kit) (rama `release`, commit `c437962`).

**Esto es un piloto de ingeniería, no un resultado.** Sirve para comprobar que el harness, las trazas y la comparación funcionan. No permite afirmar que una arquitectura gana: las muestras son chicas, hay una o dos repeticiones y hay problemas de diseño documentados abajo.

## Tarea y variantes

Dada una pregunta de alternativas y la alternativa incorrecta que eligió el estudiante, nombrar el error del catálogo que la explica. Las tres variantes tienen el mismo conocimiento del catálogo, ubicado en lugares distintos:

| Variante | Arquitectura |
|---|---|
| v0 | Una llamada con todo el catálogo y sus descripciones |
| v1 | Un router elige un grupo y un especialista responde solo con ese grupo |
| v2 | Un loop ve los nombres y carga un grupo como skill antes de responder (máximo 4 turnos) |

Todas comparten el mismo validador: si el id no es válido, hay un reintento.

## Resultados

Modelo: gpt-6-luna vía Codex CLI (`--backend codex`). Una repetición, salvo donde se indica.

### Español: 15 tareas, etiquetas BORRADOR

Las etiquetas las propuso un modelo, solo para el conjunto de desarrollo, y están pendientes de revisión del autor. **Las cifras miden concordancia con ese borrador, no acierto.**

| | v0 | v1 | v2 |
|---|---:|---:|---:|
| Concordancia con la primera etiqueta | 6/15 | 7/15 | 7/15 |
| Concordancia con cualquier etiqueta | 8/15 | 9/15 | 8/15 |
| Llamadas por tarea | 1,0 | 2,0 | 1,7 |

En varias tareas las tres variantes coinciden entre sí y discrepan de la etiqueta. Eso apunta a etiquetas borrador dudosas o a entradas del catálogo borrador que se superponen.

### Eedi: 30 tareas (10 por área), etiquetas de expertos

| | v0 | v1 | v2 |
|---|---:|---:|---:|
| Acierto | 26/30 | 26/30 | 26/30 |
| Llamadas por tarea | 1,0 | 2,0 | 1,8 |
| Latencia por tarea (s) | 19 | 33 | 26 |

- El router acertó el área en 30 de 30 casos y v2 cargó una skill en 24 de 30.
- **Esta corrida tuvo una fuga, corregida en `e1e2319`.** El prompt mostraba el área de la tarea y 11 de los 20 candidatos eran de esa área, así que se podía descartar medio catálogo sin resolver el ejercicio. Eso también vuelve trivial el ruteo.
- Hay efecto techo: con distractores al azar, la etiqueta correcta resalta y la tarea no separa arquitecturas.

### Eedi con candidatos difíciles: 60 tareas, 2 repeticiones

Corrida posterior a `a4e9ca6`. Cada tarea es una pregunta distinta con un solo distractor (20 por área). Los 21 candidatos son los primeros que entrega BM25 sobre los nombres del catálogo, consultando con la pregunta y las dos alternativas, sin ver la etiqueta. Si la etiqueta correcta no queda entre los 21, reemplaza al último y la tarea se marca `gold_inserted`. Eso pasó en 44 de las 60 tareas; en el conjunto completo, BM25 recupera la etiqueta en 368 de 1.869 tareas (20%).

| | v0 | v1 | v2 |
|---|---:|---:|---:|
| Acierto (120 = 60 tareas × 2) | 83/120 (69%) | 62/120 (52%) | 78/120 (65%) |
| Etiqueta recuperada por BM25 (32) | 21/32 | 14/32 | 16/32 |
| Etiqueta insertada (88) | 62/88 | 48/88 | 62/88 |
| Misma respuesta en ambas repeticiones | 48/60 | 40/60 | 41/60 |
| Llamadas por tarea | 1,0 | 2,0 | 1,5 |
| Latencia por tarea (s) | 24 | 32 | 28 |

Diferencia por tarea (promedio de las dos repeticiones), con IC95% bootstrap y prueba de permutación pareada por tarea:

| Contraste | Diferencia | IC95% | p |
|---|---:|---:|---:|
| v1 − v0 | −0,175 | −0,292 a −0,058 | 0,005 |
| v2 − v0 | −0,042 | −0,142 a +0,050 | 0,51 |
| v2 − v1 | +0,133 | +0,025 a +0,242 | 0,03 |

- **v1 pierde por el ruteo.** El router eligió el área de la etiqueta en 87 de 120 casos. Cuando se equivoca, el especialista no puede acertar, porque solo ve los candidatos de esa área. En esos 33 casos v0 acertó 23. En los 87 bien ruteados, v1 acertó 62 y v0 60. El router clasifica la pregunta, pero el área de cada entrada del catálogo sale del voto de las preguntas que etiqueta, y ambas difieren en 4 de las 60 preguntas.
- **En Eedi las skills no aportan información.** El catálogo de Eedi trae solo nombres, sin descripciones, así que cargar una skill repite los nombres de un área. v2 no cargó ninguna en 63 de 120 casos y cargó el área de la etiqueta en 42. Este eje mide ruteo y protocolo, no dónde vive el conocimiento; para eso hace falta un catálogo con descripciones, como el español.
- **Las tareas con etiqueta insertada no son más difíciles**, al revés: 70% contra 50 a 66%. Por construcción, la etiqueta insertada se parece menos a la pregunta que los otros 20 candidatos, y eso puede delatarla. Además, los dos subconjuntos tienen distinta mezcla de áreas. Las tareas donde BM25 sí la recupera son la medida más limpia, pero son solo 16.
- Son 60 preguntas, un modelo y una corrida. Sirven para descartar que un router con especialistas mejore esta tarea. No permiten afirmar que v0 y v2 sean equivalentes: el intervalo va de −14 a +5 puntos.
- La revisión cruzada (gpt-6.2-sol) confirmó los conteos de ruteo y de skills. También señaló que el McNemar sobre repeticiones las trata como independientes, por eso la prueba primaria es la permutación por pregunta.

### Tokens

Codex agrega su propio system prompt, unos 21 mil tokens de entrada por llamada, así que las cifras crudas reflejan sobre todo cuántas llamadas hace cada variante. Restando ese sobrecosto, el prompt propio por tarea en Eedi queda en el orden de 0,5 a 1,3 mil tokens. Para afirmar algo sobre tokens hace falta un backend de API (`--backend openai`).

## Qué falta para un resultado defendible

Según la revisión cruzada con gpt-6.2-sol y el análisis propio:

1. **Etiquetas en español hechas por el autor**, a ciegas en el conjunto de prueba. Sin eso, el eje en español solo mide concordancia con un modelo.
2. **Candidatos difíciles en Eedi:** hecho con BM25 (ver arriba). Falta un recuperador con mejor cobertura que el 20% de BM25, para que la etiqueta no tenga que insertarse y no resalte.
3. **Diseño pareado:** unas 220 preguntas reservadas, un distractor por pregunta, tres repeticiones intercaladas y un contraste primario fijado de antemano (McNemar exacto o permutación pareada, con IC95% por pregunta). En la versión actual, una sola tarea mueve entre 3 y 7 puntos.
4. **Ablaciones:** v2 sin skills, un router determinista por tema y la posición de los candidatos contrabalanceada.
5. **Tokens con un backend de API**, comparados siempre dentro del mismo backend y modelo.

## Privacidad y licencias

- Las tareas, trazas y resultados viven en `data/es/private/` y `data/eedi/`, que están fuera de git. Este informe solo tiene cifras agregadas.
- Al usar un backend alojado (Codex, Groq), el texto de las preguntas y del catálogo se envía a ese proveedor.
