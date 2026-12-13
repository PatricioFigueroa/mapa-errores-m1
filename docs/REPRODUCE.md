# Reproducción

Esta guía separa las comprobaciones que funcionan desde un checkout limpio de la evaluación de Eedi, que cada lector puede ejecutar localmente tras aceptar las reglas de Kaggle. CI usa código, fixtures inventados y resultados agregados versionados: no requiere credenciales ni datos privados, no descarga Eedi y no requiere GPU.

## Checkout limpio: fixtures y pruebas

Requisitos: Git, Python 3.12, `uv`, Node.js 24 y npm. Desde la raíz del repositorio, valida los contratos:

```powershell
uv run contracts/validate.py
uv run contracts/validate.py --only bank contracts/fixtures/bank.json
```

La suite ML se ejecuta en CPU y no descarga modelos ni datos:

```powershell
Set-Location ml
uv sync
uv run ruff check .
uv run pytest -m "not slow"
Set-Location export
uv sync --locked
uv run --locked pytest
Set-Location ../..
```

Las pruebas del servidor y la web también usan fixtures. La suite web incluye pruebas de plantillas con 300 sorteos sembrados por plantilla:

```powershell
Set-Location server
npm ci
npm run typecheck
npm test
Set-Location ../web
npm ci
npm run lint
npm test -- --watch=false
node --test scripts/check-latex.test.mjs scripts/copy-fixtures.test.mjs
Set-Location ..
```

CI además compila el servidor y la web. Para verificar la tabla de recuperación publicada, CI vuelve a generarla desde los JSON versionados y comprueba que coincide con la tabla en `docs/results/README.md`. En local, el comando solo imprime la tabla calculada; no edita el documento:

```powershell
python ml/scripts/report.py --results docs/results
```

Esto solo reconstruye la tabla a partir de los puntajes ya comprometidos. No vuelve a entrenar ni a evaluar modelos.

## Evaluación Eedi local

Esta parte es opcional y usa archivos que el usuario descarga a su propia máquina. Antes de descargar, inicia sesión en Kaggle y acepta las reglas de la competencia **Mining Misconceptions in Mathematics**. El proyecto no incluye los CSV ni los pesos entrenados de Eedi.

Desde la raíz, instala el entorno de ML y solicita el token de Kaggle sin mostrarlo en la consola. Se usa solo en esta sesión de PowerShell y se elimina después de descargar:

```powershell
Set-Location ml
uv sync
$secureToken = Read-Host "Kaggle API token" -AsSecureString
$env:KAGGLE_API_TOKEN = [System.Net.NetworkCredential]::new("", $secureToken).Password
uv run python scripts/download_eedi.py
Remove-Item Env:KAGGLE_API_TOKEN
```

El script guarda el archivo ZIP bajo `data/eedi/`. Extrae el ZIP allí para que `train.csv` y `misconception_mapping.csv` queden directamente en esa carpeta:

```powershell
$archive = Get-ChildItem ../data/eedi/*.zip | Select-Object -First 1
Expand-Archive -LiteralPath $archive.FullName -DestinationPath ../data/eedi -Force
```

Las siguientes corridas son largas y `train.py` escribe resultados en `docs/results/`. Ejecútalas en un checkout descartable; no sobrescribas resultados del checkout de trabajo. Desde `ml/`, calcula las tres líneas base en los cinco folds:

```powershell
0..4 | ForEach-Object {
  $fold = $_
  uv run python scripts/baselines.py --data ../data/eedi --fold $fold --out "../docs/results/baselines-fold$fold.json"
}
```

Luego entrena y evalúa la semilla 0 en cada fold, más las semillas 1 y 2 en el fold 0:

```powershell
0..4 | ForEach-Object {
  $fold = $_
  uv run python scripts/train.py --data ../data/eedi --fold $fold --seed 0 --out "checkpoints/fold$fold-seed0"
}
uv run python scripts/train.py --data ../data/eedi --fold 0 --seed 1 --out checkpoints/fold0-seed1
uv run python scripts/train.py --data ../data/eedi --fold 0 --seed 2 --out checkpoints/fold0-seed2
```

La salida JSON de cada corrida se guarda en `docs/results/`. Para imprimir una tabla a partir de los resultados de ese checkout:

```powershell
uv run python scripts/report.py --results ../docs/results
```

## Informe E2E con selector

El informe end-to-end requiere además generar las listas del recuperador y ejecutar un selector con un backend conversacional. El backend puede ser Codex CLI autenticado o un endpoint compatible con OpenAI y una clave proporcionada en una variable de entorno; nunca guardes claves en archivos del repositorio. También requiere los archivos locales de Eedi y los resultados/listas generados por el flujo del informe. No es parte de CI ni de la evaluación reproducible del recuperador, y no se ejecuta desde el navegador. Consulta `docs/results/eedi-e2e.md` y `docs/results/bench-piloto.md` para conocer el alcance y las limitaciones de esos informes.

## Estado de la reproducción

La ejecución de referencia por una tercera persona, con límite de 30 minutos, todavía no se ha realizado. Las pruebas automáticas no cuentan como ese ensayo humano.
