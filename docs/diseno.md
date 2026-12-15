# Mapa de errores M1 — diseño y arquitectura

Fecha: 2026-11-09 · Versión 2 (dos caras) · Repositorio `mapa-errores-m1`.

La partición de las guías entre desarrollo y prueba se fijó por regla. Se documenta en la [fase 5 de la hoja de ruta](hoja-de-ruta.md#fase-5--banco-en-español-paquete-p3).

Leyenda. **[Decidido]** indica una decisión del proyecto. **[Propuesta]** indica un diseño revisable. **[Verificado]** indica una comprobación en la fuente el 2026-11-09. **[Sin verificar]** indica que falta comprobarlo en la fuente.

## 1. Qué es

Una demo técnica de una herramienta web que propone explicaciones para las respuestas incorrectas en preguntas de alternativas de matemática. Tiene dos caras **[Decidido]**.

- **Cara estudiante (principal).** El estudiante elige un tema y responde preguntas generadas en el navegador a partir de plantillas con valores al azar. Recibe un *mapa de errores* con posibles errores conceptuales, práctica dirigida y un historial por categoría en el dispositivo.
- **Cara profesor.** El profesor ingresa una pregunta con sus alternativas y marca la correcta. El recuperador muestra posibles errores conceptuales por distractor. Una vista de etiquetado docente permite recoger juicios independientes antes de consultar predicciones.

No es un chatbot ni resuelve ejercicios. No es un agente ni usa base de datos vectorial: el catálogo tiene unas 100 entradas y se compara en memoria.

La demo muestra un modelo entrenado, su evaluación y su uso en un sitio estático en GitHub Pages **[Decidido]**. La integración con matematicas.cl quedó fuera del alcance.

Diferencia con un generador de pruebas como ThatQuiz: aquel entrega nota y lista de respuestas malas; este entrega la causa probable y qué practicar.

## 2. Objetivos, no objetivos y antiobjetivos

Objetivos:

- Un recuperador afinado que ordena los errores de un catálogo a partir de una pregunta, su respuesta correcta y un distractor.
- Una medición honesta de la transferencia inglés a español, con intervalos de confianza y criterio de fracaso fijado antes de mirar la prueba.
- Una demo que cualquiera prueba en 30 segundos sin instalar nada ni crear cuenta.
- Un repositorio reproducible: paquete Python, scripts, tests, CI, resultados en el README.

No objetivos:

- Cuentas de usuario, seguimiento por estudiante en servidor o cualquier dato personal. El progreso vive solo en el dispositivo.
- Chatbot libre, lectura de imágenes, preguntas con figuras (versión 1), respuestas abiertas, incorporación automática de preguntas al banco de evaluación y reentrenamiento automático.
- Reordenamiento con LLM, salvo que antes se demuestre que mejora el ranking.
- LangChain, LangGraph, Chroma u otra infraestructura que el problema no pide.

Antiobjetivos:

- Presentar el diagnóstico como certeza. Toda salida es una hipótesis.
- Publicar material sin derecho a hacerlo (sección 4).

## 3. Lo que ya existe

- matematicas.cl: WordPress 7.1.4 sobre Apache, con sección PAES M1, sin herramientas interactivas, con AdSense y Google Analytics. **[Verificado]**
- Guías PAES M1 generadas por Claude (fuera del repositorio), en `.md`, `.docx`, `.pdf` y fuente LaTeX en `tex/`. Cada pregunta tiene clave, habilidad, contenido, dificultad y solución. La [evaluación en español](results/es-plata.md) usa la partición de estas guías.
- Equipo de entrenamiento: GTX 1650 de 4 GB, Windows 11, `uv` con Python 3.9 a 3.14, 58 GB libres. Sin Ollama ni modelos locales.
- El autor usa Groq (`openai/gpt-oss-120b` y `openai/gpt-oss-20b`) en otro proyecto y tiene cuenta de Cloudflare. No hay presupuesto para API de pago.

## 4. Datos y licencias

| Fuente | Condición | Uso |
|---|---|---|
| Eedi, competencia Kaggle 2024 "Mining Misconceptions in Mathematics" (inglés) | Datos y pesos entrenados: CC BY-NC 4.0. La regla 7.B prohíbe redistribuir los datos. **[Verificado]** Tamaño aproximado: 1.900 preguntas, 2.600 errores. **[Sin verificar]** | Entrenar y evaluar en inglés, en local. Nunca se sube al repositorio ningún CSV ni texto del catálogo Eedi. |
| Ítems oficiales PAES de DEMRE | *Derechos reservados*. | Excluidos de esta versión. Véase D3. |
| Guías PAES M1 | Preguntas originales generadas por Claude a pedido del responsable del proyecto. Véase D1. | Banco local para la evaluación en español. Las preguntas reservadas quedan inéditas. |
| Otero et al., MaE (220 ejemplos, inglés) | MIT según su repositorio. **[Sin verificar]** | Opcional: entrenamiento sin restricción no comercial. |

- Un modelo de lenguaje redactó las entradas del catálogo en español y sus actividades de refuerzo. Son borradores sin autoría humana ni revisión docente. La demo excluye los textos de Eedi.
- GitHub Pages sirve la variante `eedi` afinada con los datos de la competencia, con atribución a Eedi, licencia CC BY-NC 4.0 y sin publicidad. El ONNX se versiona en Git LFS. `libre` identifica el export del modelo base para pruebas locales. Véase D2.

## 5. Arquitectura

### 5.1 Componentes

```
ml/ (Python)  ──genera──►  artefactos (archivos estáticos)  ──consume──►  web/ (Angular + Ionic, PWA)
                                                                              │ opcional
                                                                              ▼
                                                                         server/ (Express)  ──►  Groq
```

- **`ml/`**: carga de datos, líneas base, entrenamiento, evaluación, exportación. Solo corre en el equipo del autor.
- **Artefactos**: el único contrato entre `ml/` y `web/`. Archivos estáticos versionados (5.3).
- **`web/`**: Angular con Ionic y TypeScript, instalable como PWA **[Decidido]**. Compila a archivos estáticos alojables en cualquier hosting estático.
- **`server/`**: Express en TypeScript **[Decidido]**, sin estado ni base de datos, para las dos funciones opcionales que usan LLM. La demo pública funciona sin él.

### 5.2 Dónde corre la IA

| Función | Qué la hace | Dónde | Costo |
|---|---|---|---|
| Etiquetar distractores de las guías para evaluación | Consenso de modelos (etiquetas de plata) | Fuera de la demo | — |
| Generar preguntas de práctica y sus etiquetas | Plantillas con valores al azar | Navegador | 0 |
| Diagnosticar una pregunta nueva (cara profesor) | Recuperador ONNX cuantizado | CPU del navegador, WebAssembly | 0 |
| Ordenar texto pegado en enunciado y alternativas (opcional) | LLM vía `server/` | Groq | Cuota gratuita |
| Redactar un ejercicio de refuerzo (opcional) | LLM vía `server/` | Groq | Cuota gratuita |

Las plantillas calculan la respuesta correcta y construyen cada distractor aplicando el error que se registra como su etiqueta. La práctica funciona sin descargar el modelo. La cara profesor descarga el modelo al pedir su carga y lo guarda en el dispositivo para el uso sin conexión.

### 5.3 Contrato de artefactos

Claves en inglés, contenido en español. Todo texto matemático es Markdown con LaTeX entre `$...$`.

`catalog.json`
```json
{"version": 1, "language": "es",
 "items": [{"id": "E001", "name": "Suma numeradores y denominadores por separado",
            "description": "...", "topic": "fracciones", "activity": "..."}]}
```
`name` es el texto que se convierte en embedding. `activity` contiene la actividad de refuerzo del catálogo, disponible sin llamar a un LLM.

`bank.json`
```json
{"version": 1,
 "questions": [{"id": "G1-01", "topic": "potencias-raices", "skill": "Resolver problemas",
                "difficulty": "media", "stem": "...", "options": {"A": "...", "B": "...", "C": "...", "D": "..."},
                "answer": "B", "solution": "...",
                "tags": {"A": [{"error": "E001", "score": 0.83, "source": "gold"}]}}]}
```
`tags` tiene una entrada por distractor, ordenada de mayor a menor puntaje, con a lo más 3 errores. `source` admite `gold` (`score` = 1) y `model`. El diseño original reservaba `gold` para etiquetas humanas de referencia. Las plantillas usan ese valor para el error aplicado al construir el distractor. Su uso expresa la regla de generación y carece de validación docente.

`catalog.f32`: float32 little-endian, forma `[n, 384]`, filas normalizadas en L2, en el mismo orden que `catalog.json`.

`model/`: disposición que espera `transformers.js` (`onnx/model_quantized.onnx`, `tokenizer.json`, `config.json`).

`manifest.json`: `{model_id, variant ("eedi" | "libre"), dim, n_catalog, catalog_sha256, threshold, metrics, created}`.

Formato de texto, idéntico en entrenamiento, exportación y navegador:
```
query: Wrong answer: {wrong}\nCorrect answer: {correct}\nQuestion: {stem}
passage: {name}
```
El distractor va primero para que un enunciado largo, al truncarse, no lo elimine.

Puntaje: similitud coseno. **Abstención.** Cada candidato mostrado debe alcanzar `threshold`. Se muestran hasta tres candidatos por distractor, en orden de similitud. Si ninguno alcanza el umbral se muestra «Sin diagnóstico claro». El umbral 0,32 de la demo es provisional.

### 5.4 Mapa de errores (cara estudiante)

Para cada respuesta incorrecta se toman las etiquetas de ese distractor (hasta 3), con peso 1, 0,5 y 0,25 según su posición. Se suma por error. Un error respaldado por dos o más preguntas distintas se muestra como **patrón**. Con una sola se muestra como **posible**. Para cada patrón se ofrecen otras preguntas de práctica etiquetadas con ese error y su `activity`. La evaluación con estudiantes queda fuera del alcance de la demo.

**Historial por categoría.** En las últimas 50 prácticas terminadas, el numerador cuenta las respuestas que eligieron un distractor etiquetado con el error. El denominador cuenta las preguntas respondidas que ofrecían un distractor con ese error e incluye aciertos y otros distractores elegidos. Se cuenta cada pregunta una vez por categoría en cada práctica. La aplicación guarda para cada respuesta la corrección y las etiquetas ofrecidas y elegidas en ese momento, porque la plantilla puede reordenar las letras al volver a generar sus alternativas. Las respuestas guardadas por versiones anteriores siguen almacenadas y se muestran aparte como excluidas de este resumen.

### 5.5 Cara profesor

1. Pega texto libre. Si `server/` responde, el LLM lo ordena en enunciado, cuatro alternativas y LaTeX; si no, el profesor llena el formulario a mano.
2. Siempre revisa y corrige en un formulario con vista previa compuesta (KaTeX) **[Decidido]** y marca la correcta.
3. El recuperador corre en un Web Worker y devuelve, por distractor, hasta 3 errores con puntaje, o "sin diagnóstico claro".
4. Opcional: ingresa cuántos estudiantes marcaron cada distractor; eso solo ordena la pantalla, no entra al modelo.
5. Opcional: pide un ejercicio de refuerzo al LLM; si no hay cuota, ve la `activity` del catálogo.
6. Puede descargar la pregunta en el formato de `bank.json` para proponerla al banco. No hay escritura en servidor.

**Etiquetado independiente (`/validar`).** El profesor escribe una pregunta propia o autorizada con cuatro alternativas y una correcta. Para cada distractor elige uno o dos errores del catálogo, «Ambiguo» o «Fuera del catálogo». La vista muestra el catálogo en orden alfabético y permite buscar sin usar el modelo. La PWA almacena el catálogo al instalarse para habilitar el etiquetado sin conexión. Cada revisión queda en el navegador hasta que se elimina o se descarga.

El archivo de descarga usa `version: 1`, `source: "teacher"` y un arreglo `questions`. Cada pregunta incluye `id`, `stem`, `options`, `answer` y `labels` con los tres distractores. Cada juicio incluye `category` (`catalog`, `ambiguous` u `out_of_catalog`) y `errors` (uno o dos códigos para `catalog`, vacío en los otros casos). El ID de pregunta se deriva del SHA-256 del enunciado, las opciones y la clave para vincular revisiones independientes del mismo ítem. Se conserva el texto de la pregunta y se excluyen campos de identidad, conteos y predicciones. Véase el [protocolo de evaluación de umbrales](results/threshold-evaluation.md).

### 5.6 `server/`

| Ruta | Entrada | Salida |
|---|---|---|
| `POST /api/structure` | `{text}` (máx. 4.000 caracteres) | `{stem, options: {A,B,C,D}, answer: "A".."D" o null}` |
| `POST /api/reinforce` | `{stem, correct, wrong, error: {id, name}}` | `{exercise}` |

Clave de Groq propia del proyecto en variable de entorno; modelo por defecto `openai/gpt-oss-20b`. Límite por IP y tope diario global; al superarlos responde `429` y la web usa su respaldo. Lista de orígenes permitidos por CORS. La salida del LLM se valida contra un esquema antes de devolverla. No guarda nada. Dónde alojarlo gratis queda **[Sin verificar]**; el hosting del sitio probablemente no ejecuta Node.

### 5.7 Privacidad

Sin cuentas. Las respuestas del estudiante, los conteos del profesor y los juicios docentes permanecen en el dispositivo (`localStorage` o IndexedDB). La descarga manual de juicios incluye el texto ingresado y queda bajo el control del docente. La aplicación no envía eventos de respuestas a analítica.

## 6. Modelo y evaluación

**Recuperador [Propuesta].** `intfloat/multilingual-e5-small` (MIT, 384 dimensiones). Afinado completo con `sentence-transformers`, pérdida `CachedMultipleNegativesRankingLoss`, precisión mixta, negativos difíciles minados con el modelo sin afinar. Si no cabe en 4 GB: bajar longitud máxima, luego lote, y como último recurso LoRA. Si el modelo pequeño no alcanza: `multilingual-e5-base`, que ya no se serviría en el navegador.

**Inglés (Eedi).** Partición por pregunta: un mismo enunciado nunca queda en dos particiones. Resultados separados para errores vistos y no vistos en entrenamiento. Líneas base: frecuencia de etiqueta, BM25, e5 sin afinar, e5 afinado. Tres semillas. Métrica principal MAP@25.

**Español (guías generadas por Claude).** La [evaluación reservada con etiquetas de plata](results/es-plata.md) compara la primera sugerencia del recuperador con el consenso de modelos. El afinado con Eedi coincidió con ese consenso en el 23 % de 66 distractores reservados. El selector del informe es un experimento aparte. La demo usa el recuperador en el navegador. El acierto frente a docentes sigue sin medirse. El [protocolo de umbrales](results/threshold-evaluation.md) separa la cobertura de la precisión y las preguntas de calibración de las reservadas.

**Protocolo original de etiquetas de oro (histórico).** Aún falta ejecutar un estudio docente (D5). Los tamaños siguientes correspondían al plan inicial.

- Alcance de la versión 1: los siete temas de las guías.
- El plan preveía redactar un catálogo de 60 a 100 errores a partir del temario, la literatura y 20 preguntas de desarrollo (dos o tres por guía).
- Las otras 85 preguntas quedarían reservadas. La pauta se redactaría antes de etiquetar, con las categorías «ambiguo» y «fuera del catálogo». El etiquetado se haría sin ver predicciones.
- Para estimar el sesgo del etiquetador único, se repetiría a ciegas el 20 % dos semanas después y un segundo docente etiquetaría 30 distractores (kappa de Cohen).
- Métricas: top-1, recall@5, MRR, cobertura tras abstención; intervalos del 95 % por bootstrap sobre preguntas. Para comparar con el inglés se evalúa además sobre submuestras del catálogo Eedi del mismo tamaño.
- Variantes: catálogo en español; catálogo traducido al inglés; consulta traducida al inglés.
- Si más del 30 % de la prueba cae "fuera del catálogo", el catálogo se declara insuficiente y se amplía con preguntas nuevas, nunca con las de prueba.
- El **criterio de fracaso previsto** era publicar que el afinado no transfería si el modelo afinado no superaba a BM25 y a e5 sin afinar en español. D4 registra por separado la decisión de publicación sobre la meta de utilidad.

El plan contemplaba incorporar las etiquetas de oro como `tags` del banco inicial y usar el modelo para etiquetar las preguntas que se añadieran después.

## 7. Repositorio

```
ml/                 paquete Python y scripts (uv)
data/               eval en español: catálogo, banco, pauta, etiquetas. Datos Eedi: ignorados por git
artifacts/          generados por ml/; ignorados por git, se publican aparte
web/                Angular + Ionic (PWA)
server/             Express
docs/               este diseño, planes, resultados
.github/workflows/  CI en CPU
AGENTS.md           reglas para cualquier modelo que trabaje aquí
```

El código, los comentarios, los commits y el README están en inglés. La interfaz, el catálogo, el banco y los documentos de diseño están en español **[Decidido]**.

README, primera pantalla: una frase, GIF de la cara estudiante, enlace a la demo, tabla de resultados con intervalos y una línea de límites.

## 8. Riesgos

1. **Licencias.** Sección 4 y decisiones D1 a D3.
2. **Transferencia al español sin validación docente.** Se publica la concordancia con etiquetas de plata. La práctica usa las etiquetas de las plantillas y funciona sin el recuperador.
3. **Cobertura de la práctica.** Los temas disponibles dependen del catálogo en borrador y de las plantillas implementadas.
4. **Mapa de errores no validado.** Se presenta como hipótesis; validarlo con un curso real es trabajo posterior y requiere permiso del establecimiento.
5. **Texto pegado mal ordenado por el LLM.** La revisión en el formulario es obligatoria.
6. **Abuso del endpoint.** Límite por IP, tope diario, CORS y entradas acotadas.
7. **Descarga y caché.** El uso del recuperador sin conexión requiere cargar antes los pesos en el navegador. Véase la [guía W4 e I1](planes/2026-12-08-w4-i1.md#comprobar-el-uso-sin-conexión).

<a id="9-decisiones-abiertas-del-autor"></a>

## 9. Decisiones de publicación

| ID | Decisión |
|---|---|
| D1 | **Resuelta (2026-12-12).** Claude generó las preguntas originales de las guías a pedido del responsable del proyecto (sesiones del 2026-09-15, 2026-11-13 y 2026-11-14), con la instrucción explícita de usar la prueba oficial PAES M1 solo como referencia de estilo. Las coincidencias detectadas correspondieron a frases genéricas. Las guías son publicables. Las preguntas reservadas quedan inéditas para preservar la evaluación en español. |
| D2 | **Resuelta.** GitHub Pages sirve los pesos afinados con Eedi desde Git LFS, con atribución a Eedi, licencia CC BY-NC 4.0 y sin publicidad. |
| D3 | **Resuelta.** Los ítems oficiales de DEMRE llevan la indicación *Derechos reservados* y quedan excluidos. Esta versión no requiere solicitar autorización a DEMRE. |
| D4 | **Resuelta para la publicación como demo.** La primera sugerencia del recuperador afinado coincidió con las [etiquetas de plata](results/es-plata.md) en el 23 % de 66 distractores reservados, por debajo de la meta del 60 % top-1. Falta medir la precisión y la cobertura sobre juicios docentes. |
| D5 | **Recolección implementada.** El flujo local de etiquetado puede reunir juicios independientes sin mostrar predicciones. Quedan pendientes la recolección, la verificación de acuerdo entre docentes y la evaluación sobre etiquetas humanas. |
| D6 | **Resuelta.** El repositorio conserva el nombre `mapa-errores-m1` y el código se escribe en inglés. |

## 10. Lo que queda a quien construye

Hiperparámetros, estructura interna de cada paquete, diseño visual, textos de interfaz y límites del servidor opcional.
