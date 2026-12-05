# Benchmark piloto: una llamada, router con especialistas, loop con skills

Fecha: 2026-12-05. Harness: `ml/src/mapa_errores/bench.py` (Eedi: `bench_eedi.py`). Informe de comparación: `compare.py` de [anthropics/single-agent-loop-kit](https://github.com/anthropics/single-agent-loop-kit) (rama `release`, commit `c437962`).

**Esto es un piloto de ingeniería, no un resultado.** Sirve para comprobar que el harness, las trazas y la comparación funcionan. No permite afirmar que una arquitectura gana: las muestras son chicas, hay una sola repetición y hay problemas de diseño documentados abajo.

## Tarea y variantes

Dada una pregunta de alternativas y la alternativa incorrecta que eligió el estudiante, nombrar el error del catálogo que la explica. Las tres variantes tienen el mismo conocimiento del catálogo, ubicado en lugares distintos:

| Variante | Arquitectura |
|---|---|
| v0 | Una llamada con todo el catálogo y sus descripciones |
| v1 | Un router elige un grupo y un especialista responde solo con ese grupo |
| v2 | Un loop ve los nombres y carga un grupo como skill antes de responder (máximo 4 turnos) |

Todas comparten el mismo validador: si el id no es válido, hay un reintento.

## Resultados

Modelo: gpt-6-luna vía Codex CLI (`--backend codex`), 1 repetición.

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

### Tokens

Codex agrega su propio system prompt, unos 21 mil tokens de entrada por llamada, así que las cifras crudas reflejan sobre todo cuántas llamadas hace cada variante. Restando ese sobrecosto, el prompt propio por tarea en Eedi queda en el orden de 0,5 a 1,3 mil tokens. Para afirmar algo sobre tokens hace falta un backend de API (`--backend openai`).

## Qué falta para un resultado defendible

Según la revisión cruzada con gpt-6.2-sol y el análisis propio:

1. **Etiquetas en español hechas por el autor**, a ciegas en el conjunto de prueba. Sin eso, el eje en español solo mide concordancia con un modelo.
2. **Candidatos difíciles en Eedi:** usar un recuperador que no vea la etiqueta, en vez de distractores al azar, y reportar la cobertura de la etiqueta correcta entre los K candidatos además del acierto final.
3. **Diseño pareado:** unas 220 preguntas reservadas, un distractor por pregunta, tres repeticiones intercaladas y un contraste primario fijado de antemano (McNemar exacto o permutación pareada, con IC95% por pregunta). En la versión actual, una sola tarea mueve entre 3 y 7 puntos.
4. **Ablaciones:** v2 sin skills, un router determinista por tema y la posición de los candidatos contrabalanceada.
5. **Tokens con un backend de API**, comparados siempre dentro del mismo backend y modelo.

## Privacidad y licencias

- Las tareas, trazas y resultados viven en `data/es/private/` y `data/eedi/`, que están fuera de git. Este informe solo tiene cifras agregadas.
- Al usar un backend alojado (Codex, Groq), el texto de las preguntas y del catálogo se envía a ese proveedor.
