# Umbral de abstención y comparación de recuperadores

## Cobertura observada con el modelo publicado

Se usaron las 15 alternativas incorrectas de las cinco preguntas inventadas de `demo-artifacts/bank.json`. Sus puntajes provienen del export `all-seed0`, afinado con Eedi. El archivo guarda hasta tres etiquetas de modelo por distractor y omite los puntajes menores a 0,32. Permite medir cuántos distractores recibirían una sugerencia con umbrales iguales o superiores a 0,32.

| Umbral | Distractores de calibración con sugerencia | Distractores de calibración sin sugerencia |
|---:|---:|---:|
| 0,32 | 3/6 (50 %) | 3/6 |
| 0,40 | 3/6 (50 %) | 3/6 |
| 0,43 | 3/6 (50 %) | 3/6 |
| 0,45 | 2/6 (33 %) | 4/6 |
| 0,47 | 0/6 (0 %) | 6/6 |
| 0,50 | 0/6 (0 %) | 6/6 |

Con el umbral vigente de 0,32, en las tres preguntas reservadas hubo sugerencias para 3 de 9 distractores y abstención en los otros 6. La partición ordena IDs de preguntas por su hash con semilla 0 y asigna dos a calibración y tres a prueba. Estas preguntas permiten comprobar el procedimiento y los casos de abstención. Los resultados describen la cobertura de este conjunto inventado. El umbral de la demo sigue en 0,32 y faltan las etiquetas docentes para estimar acierto o elegir un nuevo umbral.

Desde la raíz del repositorio:

```sh
python ml/scripts/evaluate_thresholds.py --catalog demo-artifacts/catalog.json --bank demo-artifacts/bank.json --recorded-floor 0.32 --thresholds 0.32 0.40 0.43 0.45 0.47 0.50
```

## Tiempo y memoria del ONNX afinado

Medición local con el ONNX disponible en la demo pública, variante `eedi`, identificador `all-seed0`, SHA-256 `3494cd1bb60e39a67f5cd19e95ce68375d801e6edfe22b615b1d2c3e655cd0b6`. El catálogo y el manifiesto de la demo coinciden byte a byte con los del repositorio. Se midieron los 15 distractores de `contracts/fixtures/bank.json`, con el catálogo servido de 74 errores y tres repeticiones por distractor. Equipo AMD EPYC 9V74, Linux x86-64, un hilo, Python 3.12.16, ONNX Runtime 1.32.0 y Transformers 4.57.6.

| Backend | Pesos | Pico de memoria residente | Preparación | Primera consulta | Consultas posteriores p50 / p95 |
|---|---:|---:|---:|---:|---:|
| ONNX con embeddings de tokens cuantizados | 183.174.932 bytes | 694 MiB | 3.936 ms | 40,90 ms | 24,71 / 35,73 ms |

Los tiempos de consulta incluyen tokenización, inferencia, similitud y ordenamiento. La preparación incluye las importaciones del backend, la sesión y la carga de vectores del catálogo. La memoria es el máximo residente del proceso dedicado desde su inicio. Las cifras corresponden a CPU nativa y archivos locales. El navegador, la descarga y el costo de red requieren mediciones propias. El checkpoint original afinado y su ONNX completo no estuvieron disponibles para medir paridad con esta variante.

Desde `ml/export/`, con los objetos de Git LFS descargados:

```sh
uv sync --locked
uv run --locked python ../scripts/benchmark_retrieval.py --artifacts ../../demo-artifacts --bank ../../contracts/fixtures/bank.json --threads 1 --repeats 3
```

El flujo [Published ONNX CPU benchmark](../../.github/workflows/benchmark-onnx.yml) descarga los objetos LFS y deja resultados agregados en el registro del trabajo. El equipo de CI puede producir tiempos y picos de memoria diferentes.

## Paridad y rendimiento del modelo base

En una corrida independiente se comparó `intfloat/multilingual-e5-small` sin afinar en PyTorch FP32, en el grafo ONNX FP32 publicado con el modelo base y en ese mismo grafo con la tabla de embeddings de tokens cuantizada a INT8 mediante `quantize_token_embeddings`. Se usaron las cinco preguntas inventadas de `contracts/fixtures/bank.json` (15 distractores) y las 74 entradas de `demo-artifacts/catalog.json`. Cada backend corrió en su propio proceso en un AMD EPYC 9V74, con un hilo y tres repeticiones por distractor. Los percentiles corresponden a las 45 consultas posteriores a la primera consulta de cada proceso. Incluyen tokenización, inferencia, similitud y ordenamiento.

| Backend | Latencia p50 (ms) | Latencia p95 (ms) | Pico de memoria residente (MiB) |
|---|---:|---:|---:|
| PyTorch FP32 | 53,92 | 70,41 | 805 |
| ONNX FP32 | 32,09 | 54,59 | 1.501 |
| ONNX con embeddings de tokens cuantizados | 23,25 | 33,51 | 954 |

| Comparación | Misma primera sugerencia | Mismos cinco candidatos | Mismo orden de los cinco | Cambios de abstención a 0,32 |
|---|---:|---:|---:|---:|
| PyTorch FP32 y ONNX FP32 | 15/15 | 15/15 | 15/15 | 0/15 |
| PyTorch FP32 y ONNX cuantizado | 15/15 | 14/15 | 12/15 | 0/15 |
| ONNX FP32 y ONNX cuantizado | 15/15 | 14/15 | 12/15 | 0/15 |

El ONNX cuantizado obtuvo la menor latencia de esta corrida. Su pico de memoria fue menor que el de ONNX FP32 y mayor que el de PyTorch FP32. La comparación de abstención cuenta cambios entre mostrar alguna sugerencia y abstenerse por completo. La muestra es pequeña y los tres distractores de cada pregunta comparten enunciado. La paridad del modelo afinado `all-seed0`, la precisión con etiquetas docentes y el rendimiento en navegador requieren mediciones propias.

Para repetir la comparación, descarga una copia local de una misma revisión de `intfloat/multilingual-e5-small` que incluya el checkpoint de Sentence Transformers, su tokenizador y el grafo oficial `onnx/model.onnx`. Guarda esa copia en `artifacts/e5-base-checkpoint/` y registra la revisión utilizada. Desde `ml/export/`, prepara la variante cuantizada y sus vectores de catálogo con las funciones del exportador:

```sh
uv sync --locked
uv run --locked python - <<'PY'
import sys
from pathlib import Path

from transformers import AutoTokenizer

sys.path.insert(0, str(Path('../src').resolve()))
from mapa_errores.browser_export import (
    MODEL_FILE, QuantizedEncoder, catalog_f32, catalogue_texts, json_bytes,
    make_manifest, quantize_token_embeddings, read_json,
)

checkpoint = Path('../../artifacts/e5-base-checkpoint')
out = Path('../../artifacts/e5-base-benchmark')
model = out / 'model'
quantize_token_embeddings(checkpoint / 'onnx/model.onnx', model / MODEL_FILE)
AutoTokenizer.from_pretrained(checkpoint, local_files_only=True).save_pretrained(model)

catalog_path = Path('../../demo-artifacts/catalog.json')
catalog = read_json(catalog_path)
catalog_bytes = catalog_path.read_bytes()
(out / 'catalog.json').write_bytes(catalog_bytes)
manifest = make_manifest('intfloat/multilingual-e5-small', 'libre', 0.32, catalog_bytes, len(catalog['items']))
(out / 'manifest.json').write_bytes(json_bytes(manifest))
encoder = QuantizedEncoder(model, threads=1)
(out / 'catalog.f32').write_bytes(catalog_f32(encoder.encode(catalogue_texts(catalog))))
PY

uv run --locked python ../scripts/benchmark_retrieval.py \
  --artifacts ../../artifacts/e5-base-benchmark --bank ../../contracts/fixtures/bank.json \
  --pytorch ../../artifacts/e5-base-checkpoint --onnx-fp32 ../../artifacts/e5-base-checkpoint/onnx/model.onnx \
  --threads 1 --repeats 3 --threshold 0.32 --out ../../artifacts/benchmark-e5-base.json
```

## Medición con etiquetas de referencia

La exportación anónima de la cara docente tiene `version: 1`, `source: "teacher"` y `questions`. Cada pregunta aporta `id`, `stem`, `options` con claves A–D, `answer` y `labels` para sus tres distractores. Cada juicio es `{"category": "catalog", "errors": ["E001"]}`, con uno o dos IDs válidos en orden, o usa `ambiguous` / `out_of_catalog` con `errors: []`. La pauta del sitio oculta el recuperador durante el etiquetado. Mantén archivos de preguntas, etiquetas y rankings en `data/es/private/` o `artifacts/`. Registra allí también el procedimiento y la procedencia de las preguntas y etiquetas.

Fija los grupos de calibración y prueba antes de mirar los puntajes. Usa un JSON con arrays `dev` y `test` de IDs de preguntas. Todas las alternativas de una pregunta quedan en el mismo grupo. La herramienta rechaza IDs repetidos, contenido duplicado, preguntas sin asignación y solapamientos. Para una exploración reproducible sin lista previa, omite `--split` y conserva la semilla y la fracción solicitada. Varias exportaciones de preguntas distintas pueden pasar como opciones `--teacher` repetidas. Si varios docentes revisan una misma pregunta, prepara una sola referencia consensuada según una pauta fijada previamente.

Desde `ml/export/`:

```sh
uv run --locked python ../scripts/benchmark_retrieval.py --artifacts ../../demo-artifacts --teacher ../../data/es/private/teacher.json --rankings-out ../../artifacts/teacher-rankings
uv run --locked python ../scripts/evaluate_thresholds.py --catalog ../../demo-artifacts/catalog.json --teacher ../../data/es/private/teacher.json --predictions ../../artifacts/teacher-rankings/onnx_quantized.json --split ../../data/es/private/teacher-split.json --out ../../artifacts/threshold-teacher.json
```

Para etiquetas de plata, pasa `--bank` con el banco local y `--labels` con filas por distractor, en lugar de `--teacher`. Cada fila indica `question_id`, `option`, `category` y `errors`. También se admite el formato de exportación P5 con `error` y `second_error` opcional. Usa `--label-source silver` y la partición versionada `data/es/split.json` para evaluar las guías. El banco, los rankings y el archivo de etiquetas deben corresponder al mismo catálogo. Las filas sin etiqueta se informan como `unlabeled`. Las cifras con plata miden concordancia con los modelos que etiquetaron.

Las predicciones nuevas del benchmark incluyen `scores`, con un puntaje coseno por ID de `ranking` en el mismo orden descendente. Las predicciones anteriores con solo `score` permiten medir cobertura y top-1. Si faltan puntajes necesarios para evaluar top-3, sus métricas agregadas se representan con `null`.

- El barrido trabaja solo sobre calibración. Por defecto acepta los puntos con al menos 10 distractores juzgados que reciben sugerencia y una precisión de primera sugerencia de al menos 0,60. Usa `--minimum-answers` y `--minimum-precision` para aplicar un criterio fijado con antelación.
- La precisión de primera sugerencia divide los aciertos por todas las sugerencias con juicio. Una sugerencia sobre un caso ambiguo o fuera de catálogo cuenta como una sugerencia sin respaldo. Un distractor etiquetado en catálogo acierta si la sugerencia coincide con cualquiera de sus IDs.
- Entre los umbrales que cumplen, elige el que cubre más distractores juzgados. Los empates se resuelven por mayor precisión y luego por mayor umbral. Si ninguno cumple, el JSON deja vacíos el umbral seleccionado y su evaluación reservada.
- La prueba se consulta una vez con el umbral seleccionado y también muestra el punto de operación preexistente de 0,32. El informe incluye cobertura, abstención y numeradores y denominadores por categoría. Para distractores en catálogo, incluye top-1 y top-3 entre los que recibieron sugerencias y sobre el total. En top-3 solo cuenta un candidato si su puntaje alcanza el umbral, igual que en la demo. Una métrica con denominador vacío se representa con `null`.

## Comparación con respuestas guardadas de un LLM

Agrega `--llm ../../artifacts/llm-predictions.json` al evaluador. El archivo local usa `version: 1`, un `source` descriptivo, `catalog_sha256` y `queries_sha256` del JSON de rankings del recuperador, y una fila en `rows` por cada par `question_id` y `option`. Una fila exitosa tiene `status: "ok"` y `ranking` con los IDs propuestos en orden. Usa `status: "abstain"` para una abstención explícita o `status: "error"` para un intento fallido, ambos con `ranking: []`. Guarda una corrida por archivo. Para adaptar una salida existente de `bench.py`, cruza su `prompt_id` con la pareja pregunta y alternativa, y usa el ID de `answer` para crear el ranking. Si la corrida cubre solo parte del banco, construye un insumo común con esa misma cohorte antes de generar los rankings y documenta la selección.

El informe usa solo la partición reservada. Muestra cobertura y fallos sobre el total, además de la diferencia de top-1 y el número de aciertos ganados y perdidos sobre las mismas respuestas completadas. El recuperador aplica el umbral calibrado, o el fijo de 0,32 si no hubo uno calibrado. Los scripts leen resultados existentes sin llamar a proveedores. La [evaluación histórica de plata](es-plata.md) contiene la comparación previa de un selector contra la primera sugerencia. El uso de modelos de la misma familia para seleccionar y etiquetar puede aumentar su concordancia.
