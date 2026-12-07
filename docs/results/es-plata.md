# Español con etiquetas plata: ¿el buscador entrenado en inglés sirve para PAES?

Fecha: 2026-12-07. **Las etiquetas de este informe las pusieron modelos, no docentes.** Las cifras miden concordancia con el consenso de esos modelos. Sirven para ver la dirección de un efecto, no como acierto. Solo cifras agregadas; las preguntas y las etiquetas quedan fuera de git (`data/es/private/`).

## Etiquetas

Cinco etiquetadores marcaron a ciegas, de forma independiente, las 414 alternativas incorrectas de las 138 preguntas del banco (42 de desarrollo y 96 reservadas). El catálogo es el borrador de 74 errores con descripción. Cada etiquetador podía responder "ninguno".

| Etiquetador | Alternativas etiquetadas |
|---|---:|
| gpt-6-luna, corrida 1 | 90 |
| gpt-6-luna, corrida 2 | 103 |
| gpt-6-luna, corrida 3 | 91 |
| gpt-6.2-sol | 156 |
| Qwen 4B local (Ollama, una pregunta por llamada) | 350 |

- Los modelos de OpenAI coinciden mucho entre sí: entre 89% y 95% de las veces, cuando ambos etiquetan.
- Qwen coincide con ellos solo entre 33% y 51% de las veces. O ve otra cosa, o se equivoca más; sin un docente no se puede saber cuál.
- **Plata (todos):** la etiqueta que eligen al menos 3 de los 5. Son 24 alternativas de desarrollo y 66 reservadas.
- **Plata (sin luna):** gpt-6.2-sol y Qwen coinciden. Son 35 alternativas reservadas. Este juego no depende de gpt-6-luna, que es el modelo que se evalúa como selector.

## Buscadores en las preguntas reservadas

Catálogo completo de 74 errores. Acierto en primera posición y presencia de la etiqueta entre los primeros K:

| Buscador | Plata (todos), 66: top-1 | recall@5 | recall@10 | Plata (sin luna), 35: top-1 | recall@5 | recall@10 |
|---|---:|---:|---:|---:|---:|---:|
| BM25 | 6% | 15% | 35% | 3% | 9% | 31% |
| E5 sin afinar | 15% | 35% | 48% | 14% | 40% | 54% |
| E5 afinado con Eedi en inglés | **23%** | **59%** | **62%** | **26%** | **63%** | **69%** |

El afinado con datos en inglés mejora la búsqueda en el catálogo en español con los dos juegos de etiquetas. Esto no tiene la circularidad del selector, porque ningún buscador participó en el etiquetado.

## Selector sobre la lista del buscador (preguntas reservadas)

Una llamada a gpt-6-luna elige entre los 10 primeros candidatos del buscador afinado, en las 66 alternativas reservadas con plata (todos), con dos repeticiones (132 intentos, ningún fallo):

| Etiquetas | Primera sugerencia del buscador | Selector |
|---|---:|---:|
| Plata (todos), 66 alternativas | 22,7% | **51,5%** (+28,8 puntos; IC95% por pregunta de +17,4 a +40,9) |
| Plata (sin luna), 29 de esas alternativas | 27,6% | **63,8%** |

- El selector corrigió 42 intentos en que la primera sugerencia fallaba y perdió 4.
- Cuando la etiqueta está entre los 10, la elige en el 82,9% de los intentos.
- gpt-6-luna participó en el etiquetado de plata (todos), así que esa cifra puede estar inflada. Con plata (sin luna), que no depende de gpt-6-luna, la mejora se mantiene.

## Selector sobre la lista del buscador (desarrollo, exploratorio)

En las 71 alternativas de desarrollo con alguna etiqueta de Haiku o de gpt-6.2-sol, una llamada a gpt-6-luna que elige entre los 10 primeros del buscador afinado acertó 33,8%, contra 11,3% de la primera sugerencia (+22,5 puntos, IC95% por pregunta de +12,0 a +33,8). Como gpt-6.2-sol es del mismo proveedor que el selector, esta cifra puede estar inflada.

## Límites

- Sin etiquetas docentes no hay acierto, solo concordancia con modelos.
- El catálogo es un borrador y no cubre todos los temas del banco (por ejemplo, fracciones).
- Muestras chicas: 66 y 35 alternativas reservadas.
