# ¿El agente mejora al buscador afinado? Resultado en Eedi (tarea completa)

Fecha: 2026-12-07. Diseño fijado antes de correr en [preregistro-eedi-e2e.md](preregistro-eedi-e2e.md) (commit `91d4411`). Código: `ml/src/mapa_errores/bench.py`, `bench_eedi.py` y `bench_retrieval.py`. Este informe solo tiene cifras agregadas; las tareas y las respuestas quedan fuera de git.

## Montaje

- 375 preguntas del fold 0 de Eedi, un distractor etiquetado por pregunta. Catálogo completo: 2.587 errores.
- Buscador: E5 afinado con los folds 1 a 4 (`scripts/train.py --fold 0`). Al reentrenarlo reprodujo su resultado publicado: MAP@25 0,2134 contra 0,2134, con recall@25 y top-1 idénticos.
- Lista natural de 25 candidatos, sin insertar la etiqueta correcta.
- Selector: gpt-6-luna vía Codex CLI, dos repeticiones por tarea, 2.250 filas y ningún fallo de conexión.

**Desviación del pre-registro.** El pre-registro decía que v0 vería los 25 candidatos en el orden del buscador. En la corrida, v0 los vio agrupados por área y en el orden del buscador dentro de cada área: el orden completo se mantuvo en 30 de 375 preguntas y la primera sugerencia apareció primero en 156. La métrica, el contraste y la regla de decisión no cambiaron.

## Resultado primario

| | Acierto de la tarea completa |
|---|---:|
| BM25, primera sugerencia | 2,9% |
| E5 sin afinar, primera sugerencia | 2,7% |
| E5 afinado, primera sugerencia | 9,3% |
| E5 afinado: la etiqueta está entre las 25 | 55,5% (techo del selector) |
| **v0: una llamada elige entre las 25** | **23,2%** |

v0 supera a la primera sugerencia del buscador afinado en **+13,9 puntos** (IC95% por pregunta de +9,7 a +18,0; permutación pareada: ninguna de 20.000 permutaciones alcanzó la diferencia observada, p < 0,0001). Se cumple la regla de decisión pre-registrada (al menos +5 puntos y límite inferior del IC mayor que 0): **el agente se gana su lugar**.

- El selector corrigió 131 intentos en que la primera sugerencia fallaba (84 preguntas) y perdió 27 en que acertaba (19 preguntas), sobre 750 intentos.
- Cuando la etiqueta está entre las 25, v0 la elige en el 41,8% de los intentos.
- La mejora se mantiene con errores que el buscador nunca vio al entrenar: +13,6 puntos en 99 tareas (IC95% de +5,6 a +21,2).

## Arquitecturas (secundario)

| | Acierto | Diferencia con v0 | Llamadas por tarea | Latencia por tarea |
|---|---:|---:|---:|---:|
| v0, una llamada | 23,2% | | 1,0 | 27 s |
| v1, router y especialista | 17,6% | −5,6 puntos (p = 0,001) | 2,0 | 38 s |
| v2, loop con skills | 24,0% | +0,8 puntos (p = 0,67) | 1,4 | 33 s |

Se repite lo del piloto: el router pierde acierto porque, si elige mal el área, el especialista no ve la etiqueta. El loop empata con la llamada única y cuesta más llamadas.

## Lectura

- Con una lista natural, el cuello de botella es la búsqueda: la etiqueta está entre las 25 solo en el 55,5% de las tareas. Un selector que mejore no puede pasar ese techo; un buscador mejor sí lo sube.
- Para la aplicación, la arquitectura que conviene es la más simple que gana: buscador afinado más una sola llamada que elige. Ni router ni loop agregan acierto.
- La llamada cuesta unos 27 segundos con Codex CLI. En la cara del profesor eso es aceptable como segunda etapa opcional; la primera sugerencia del buscador sigue disponible al instante y sin servidor.

## Revisión cruzada

gpt-6.2-sol revisó la corrida y el análisis. Reprodujo las cifras, confirmó que las 3.476 parejas de entrenamiento no comparten preguntas ni enunciados con el fold 0, que el checkpoint guardado reproduce exactamente las 375 listas y que cambiar las etiquetas correctas no altera ningún prompt (el selector no las ve). Señaló la desviación de orden descrita arriba.

## Ablación: orden al azar (exploratoria, decidida después de ver el resultado)

Se repitió v0 con los mismos 375 candidatos, pero en un orden al azar fijo por pregunta y repetición (`bench run --shuffle`), de modo que el selector no sabe cuál era la primera sugerencia del buscador.

| | Acierto | Frente al buscador solo |
|---|---:|---:|
| v0 con el orden del buscador | 23,2% | +13,9 puntos |
| v0 con orden al azar | 20,7% | +11,3 puntos (IC95% de +6,8 a +15,6) |

El orden del buscador aporta poco: con orden al azar el acierto baja 2,5 puntos (IC95% de −5,5 a +0,4; p = 0,11). La mayor parte de la mejora viene de que el selector lee la pregunta y los candidatos, no de copiar la primera sugerencia.

## Límites

- Es inglés y Eedi. No dice nada todavía sobre el catálogo en español ni sobre preguntas PAES.
- Un solo modelo selector y un solo checkpoint. El selector es un modelo comercial que pudo haber visto los datos públicos de Eedi; eso no se puede descartar desde aquí.
- El selector ve las 25 agrupadas por área. El orden al azar se probó después y quita 2,5 puntos (ver arriba).
- Las áreas de los errores que no aparecen en los folds 1 a 4 se asignan por el nombre más parecido, y no coinciden con el área de la pregunta en cerca del 27% de esas tareas, contra 11% en las demás. Eso perjudica a v1 y v2, no a v0 ni al buscador.
