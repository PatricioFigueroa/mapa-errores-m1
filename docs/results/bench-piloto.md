# Benchmark piloto: una llamada, router con especialistas, loop con skills

Fecha: 2026-12-05. Harness: `ml/src/mapa_errores/bench.py` (Eedi: `bench_eedi.py`). Informe de comparación: `compare.py` de [anthropics/single-agent-loop-kit](https://github.com/anthropics/single-agent-loop-kit) (rama `release`, commit `c437962`).

**Esto es un piloto de ingeniería, no un resultado.** Sirve para comprobar que el harness, las trazas y la comparación funcionan. No permite afirmar que una arquitectura gana: las muestras son chicas, hay una o dos repeticiones y hay problemas de diseño documentados abajo. Las cifras de las corridas históricas se conservan como agregados. Las trazas y los comandos exactos de esas corridas no están publicados.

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
- El acierto con etiqueta insertada frente a recuperada fue 70,5 % frente a 65,6 % en v0, 54,5 % frente a 43,8 % en v1 y 70,5 % frente a 50,0 % en v2. Por construcción, la etiqueta insertada se parece menos a la pregunta que los otros 20 candidatos, y eso puede delatarla. Además, los dos subconjuntos tienen distinta mezcla de áreas. Las tareas donde BM25 sí la recupera son la medida más limpia, pero son solo 16.
- En estas 60 preguntas, con un modelo y dos repeticiones, v1 obtuvo menos aciertos que v0. No permiten afirmar que v0 y v2 sean equivalentes: el intervalo va de −14 a +5 puntos.
- La revisión cruzada (gpt-6.2-sol) confirmó los conteos de ruteo y de skills. También señaló que el McNemar sobre repeticiones las trata como independientes, por eso la prueba primaria es la permutación por pregunta.

### Eedi: tamaño de la lista de candidatos

Mismas 60 preguntas y mismo distractor, con 21, 100 y 300 candidatos de BM25. Dos repeticiones por K.

| K | Etiqueta insertada | v0 | v1 | v2 | v1 − v0 (p) | v2 − v0 (p) |
|---:|---:|---:|---:|---:|---:|---:|
| 21 | 44/60 | 69% | 52% | 65% | −17,5 (0,005) | −4,2 (0,51) |
| 100 | 31/60 | 53% | 42% | 51% | −11,7 (0,05) | −2,5 (0,77) |
| 300 | 25/60 | 37% | 34% | 40% | −2,5 (0,77) | +3,3 (0,57) |

- **Las tres variantes pierden acierto al crecer K, y la desventaja del router se achica.** Entre K=21 y K=300, la diferencia v1 − v0 cambió en +15 puntos (p=0,014, exploratorio).
- **No se explica solo por la etiqueta insertada.** El cambio también aparece en las 16 preguntas donde BM25 recupera la etiqueta en todos los K, y en las 25 donde siempre se inserta. En las 16 preguntas siempre recuperadas, v0 baja de 21/32 a 10/32 aciertos y v1 se mantiene entre 9 y 14. Las listas están anidadas: cada lista más grande contiene a la más chica.
- **Lectura:** una sola llamada se degrada más rápido que un especialista cuando la lista crece, como predice la tesis del kit. Pero en K=300 ninguna variante le gana con claridad a v0. Además, al crecer K también cambian las áreas que ve el router y el tamaño del grupo del especialista.
- v2 cargó skills todavía menos: 32 de 120 casos en K=100 y 25 en K=300. Las áreas del catálogo se derivan de etiquetas que incluyen estas mismas preguntas, así que esto no es una evaluación con datos reservados.

### Español con descripciones: etiquetas plata

Es el único eje donde una skill carga conocimiento: el catálogo borrador tiene 74 entradas con descripción. No hay etiquetas de expertos. Dos modelos etiquetaron a ciegas las 42 preguntas de desarrollo, sin ver las etiquetas del otro: Claude Haiku (el borrador anterior, que admite varias etiquetas o ninguna) y gpt-6.2-sol con razonamiento alto (una etiqueta o null). De 126 distractores, Haiku etiquetó 65 y gpt-6.2-sol 40. De los 34 que etiquetaron ambos, coincidieron en 22, que forman el conjunto **plata**. La corrida usó los 71 distractores que etiquetó al menos uno de los dos, y cada respuesta se califica contra los tres juegos de etiquetas. **Las cifras son concordancia con etiquetas de modelos, no acierto.**

| Etiquetas | v0 | v1 | v2 | v2 − v0 |
|---|---:|---:|---:|---:|
| Plata (22 distractores, 20 preguntas) | 22/44 | 24/44 | 30/44 | +18 puntos, p≈0,06 |
| gpt-6.2-sol (40 distractores) | 33/80 | 31/80 | 43/80 | +12,5 puntos, p entre 0,06 y 0,11 |
| Haiku, cualquiera de sus etiquetas (65) | 46/130 | 54/130 | 53/130 | +5,4 puntos, p>0,3 |

Los p salen de una permutación pareada agrupada por pregunta, porque los distractores de una misma pregunta no son independientes. El rango para gpt-6.2-sol se debe a que el análisis propio y la revisión cruzada agruparon distinto.

- **v2 concuerda más con las etiquetas de gpt-6.2-sol y con la plata, sin llegar a significancia.** Las diferencias con las etiquetas de Haiku y entre v1 y v0 son inciertas. Aquí el router acierta el grupo en 120 de 142 casos, porque solo hay dos grupos.
- v2 cargó una skill en 62 de 142 casos, más que en Eedi, y cargó el grupo de la etiqueta en 51.
- **Posible circularidad:** gpt-6.2-sol y gpt-6-luna son del mismo proveedor, y la plata se elige por acuerdo. En los 12 distractores donde los anotadores discrepan, v2 concuerda 3 veces menos con gpt-6.2-sol y 4 veces más con Haiku que v0. Estos datos no permiten medir ese sesgo.
- **Lo que se puede afirmar:** en el conjunto de desarrollo, el loop con skills concuerda algo más con etiquetas de modelos. Falta medir el acierto contra etiquetas del autor y el efecto de cargar la skill en sí.

### Tokens

Codex agrega su propio system prompt, unos 21 mil tokens de entrada por llamada, así que las cifras crudas reflejan sobre todo cuántas llamadas hace cada variante. Restando ese sobrecosto, el prompt propio por tarea en Eedi queda en el orden de 0,5 a 1,3 mil tokens. Para afirmar algo sobre tokens hace falta un backend de API (`--backend openai`).

## Qué falta para un resultado defendible

Según la revisión cruzada con gpt-6.2-sol y el análisis propio:

1. **Etiquetas en español hechas por el autor** (histórico; fuera del alcance, ver D5 en diseno.md), a ciegas en el conjunto de prueba. Es el eje donde v2 muestra una señal (ver etiquetas plata), y sin esas etiquetas solo mide concordancia con modelos.
2. **Cobertura en Eedi:** el buscador afinado recuperó la etiqueta entre los primeros 25 en el 55,5 % de las tareas reservadas, con listas naturales.
3. **Diseño pareado:** completado en Eedi con 375 preguntas reservadas, un distractor por pregunta, dos repeticiones y contraste primario pre-registrado. Véase [eedi-e2e.md](eedi-e2e.md).
4. **Ablaciones pendientes de medir:** v2 sin skills, router determinista por tema y orden de candidatos. El harness ya admite `run --shuffle`.
5. **Tokens con un backend de API**, comparados siempre dentro del mismo backend y modelo.

## Comparación con la primera sugerencia del buscador

Esta modalidad mide la tarea completa: el buscador ordena el catálogo entero, se toman sus primeros K sin insertar la etiqueta correcta y un modelo elige entre ellos. Si la etiqueta no entra en la lista, el caso cuenta como fallo. Así se ve si el modelo corrige la primera sugerencia del buscador o la empeora. Sirve con BM25, con E5 base o con un checkpoint afinado.

Reglas para que la medida sea válida:

- **Eedi:** construir las tareas con `--fold F` y usar el checkpoint entrenado con el mismo `--fold F` (`scripts/train.py --fold F --keep-model`). Con `--fold`, las tareas salen solo de las preguntas de ese fold, el catálogo trae los 2.587 errores (no solo los etiquetados) y las áreas se votan con las otras preguntas. Sin `--fold`, el catálogo tiene solo los errores etiquetados y la búsqueda sale más fácil que en `docs/results/`.
- **Español:** usar las preguntas reservadas con las etiquetas docentes, una vez cerrados el catálogo y la pauta. Elegir K en desarrollo.
- Por defecto, v0 conserva el orden del buscador dentro de cada área. v1 muestra solo el área elegida. v2 ve la lista global y conserva el orden dentro de cada skill. `run --shuffle` cambia el orden de presentación por tarea y repetición y conserva la primera sugerencia de referencia.
- `run` rechaza un catálogo distinto del que usó `shortlist`: cada tarea guarda un hash del catálogo.

Desde `ml/`, este ejemplo usa solo los datos **inventados** del repositorio:

```sh
uv run python -m mapa_errores.bench_eedi --data tests/fixtures/eedi --out ../artifacts/fixture
uv run python -m mapa_errores.bench shortlist --tasks ../artifacts/fixture/tasks.jsonl --catalog ../artifacts/fixture/catalog.json --k 2 --out ../artifacts/fixture/natural.jsonl
uv run python -m mapa_errores.bench run --tasks ../artifacts/fixture/natural.jsonl --catalog ../artifacts/fixture/catalog.json --variant v0 --flow ../artifacts/fixture/run --model NOMBRE_DEL_MODELO --reps 2
```

`shortlist` imprime cuántas tareas tienen una etiqueta aceptada en primera posición (`top1_hits`) y entre las K (`recovered`). Para un checkpoint, agregar `--encoder RUTA_AL_CHECKPOINT`. `run` imprime, sobre los intentos completados de esa variante, cuántos errores corrige el selector (`fixed`) y cuántos aciertos pierde (`broken`). La diferencia de acierto es `(fixed - broken) / completed`, y se acepta cualquiera de las etiquetas válidas del distractor. Los fallos de conexión van aparte, así que `completed`, `recovered` y `baseline_hits` son por variante y no se comparan directo con lo que imprime `shortlist`. Para la incertidumbre, agrupar las repeticiones por pregunta. La corrida reservada de Eedi está en [eedi-e2e.md](eedi-e2e.md). Sigue pendiente la evaluación reservada en español con etiquetas docentes.

## Privacidad y licencias

- Las tareas y trazas se guardan en rutas locales ignoradas por git, como `data/es/private/`, `data/eedi/` o `artifacts/`. Este informe publica cifras agregadas.
- Al usar un backend alojado (Codex, Groq), el texto de las preguntas y del catálogo se envía a ese proveedor.
