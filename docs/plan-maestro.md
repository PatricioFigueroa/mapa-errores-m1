# Plan maestro

Especificación: [diseno.md](diseno.md). Este documento reparte el trabajo en paquetes que pueden ejecutar modelos distintos (Claude, Codex u otros) sin pisarse. Cada paquete toca solo sus carpetas y termina en algo comprobable.

El paso a paso con comandos, resultados esperados y fuentes está en [hoja-de-ruta.md](hoja-de-ruta.md).

## Cómo se trabaja

1. Un paquete, una rama (`pkg/<id>-<slug>`), un pull request o merge a `main`.
2. Antes de empezar un paquete que no tiene plan detallado, el modelo que lo toma escribe ese plan en `docs/planes/AAAA-MM-DD-<id>.md` a partir de `diseno.md`, con tareas, firmas y pruebas, y lo deja revisar por el autor.
3. Al terminar, actualiza la tabla de estado de este archivo y anota en `docs/bitacora.md` una línea: fecha, paquete, modelo, qué quedó hecho y qué no se verificó.
4. Los contratos (`contracts/`) solo cambian con un commit propio que actualice también `diseno.md` y los fixtures.

Texto para entregar un paquete a cualquier modelo:

```
Lee AGENTS.md y docs/diseno.md. Ejecuta el paquete <ID> de docs/plan-maestro.md
(plan detallado: docs/planes/<archivo>, si existe; si no, escríbelo primero y detente
para revisión). Toca solo las carpetas del paquete. Termina cuando pasen los criterios
de aceptación; actualiza la tabla de estado y docs/bitacora.md.
```

## Paquetes

Tamaño: S = una sesión, M = dos o tres, L = una semana de tardes.

| ID | Paquete | Carpetas | Depende de | Tamaño | Criterio de aceptación |
|---|---|---|---|---|---|
| C0 | Contratos y fixtures: JSON Schema de `catalog.json`, `bank.json` y `manifest.json`; fixture con 5 preguntas inventadas y 6 errores, con `catalog.f32` falso | `contracts/` | — | S | Un test valida los fixtures contra los esquemas |
| P1 | Núcleo ML: métricas, carga de Eedi, líneas base, primer afinado, CLI. Plan: [planes/2026-11-09-nucleo-ml.md](planes/2026-11-09-nucleo-ml.md) | `ml/`, raíz | H1 | M | El afinado supera a e5 sin afinar en la partición 0 |
| P2 | Validación completa: 5 particiones, 3 semillas, vistos y no vistos, variante `libre` | `ml/`, `docs/results/` | P1 | M | Tabla con media y dispersión para las cuatro líneas base |
| P3 | Activos en español: script que convierte las guías a `bank.json`; plantillas de catálogo, pauta y etiquetas | `ml/scripts/`, `data/es/` | C0, D1 | M | `bank.json` con 105 preguntas valida contra el esquema; LaTeX compila en KaTeX |
| P4 | Evaluación en español: tres variantes, bootstrap, umbral de abstención, decisión escrita | `ml/`, `docs/results/` | P2, H2, H3 | M | Tabla de brecha con intervalos y decisión frente al criterio de fracaso |
| P5 | Exportación: ONNX cuantizado, paridad con Python, `catalog.f32`, `manifest.json`, etiquetas del banco | `ml/`, `artifacts/` | P4 | M | Top-25 de ONNX igual al de PyTorch en 20 consultas; artefactos validan contra `contracts/` |
| W1 | Esqueleto web: Angular + Ionic, rutas, componente de matemática con KaTeX, servicios que leen artefactos (con fixtures), CI | `web/` | C0 | M | `ng build` y tests pasan; la página muestra una fracción compuesta desde el fixture |
| W2 | Cara estudiante: selección de tema, cuestionario, mapa de errores (diseño 5.4), práctica dirigida, progreso en el dispositivo | `web/` | W1 | L | Test de la agregación con casos conocidos; recorrido completo con fixtures |
| W3 | Cara profesor: formulario con vista previa, recuperador en Web Worker con `transformers.js`, abstención, conteos, descarga de la pregunta | `web/` | W1 | L | Con el modelo base sin afinar, la página ordena los 6 errores del fixture sin servidor |
| W4 | PWA: instalación, caché del modelo, uso sin conexión, tiempos de carga medidos | `web/` | W2, W3 | M | Segunda visita sin red funciona; tiempos anotados en `docs/results/` |
| L1 | Etiquetado docente local y ciego a predicciones | `web/` | W3, W4 | M | Una pregunta propia tiene tres juicios explícitos y una descarga JSON sin identidades ni conteos |
| S1 | Servidor Express: `/api/structure` y `/api/reinforce`, límites, validación de esquema, proveedor simulado en tests | `server/` | C0 | M | Tests pasan sin red; con la cuota agotada responde `429` |
| I1 | Integración: artefactos reales en la web, respaldo sin servidor, despliegue, README en inglés, ficha del modelo | todo | P5, W4, S1, D2 | L | Un tercero reproduce la evaluación en 30 minutos; demo pública arriba |

Tres pistas avanzan en paralelo desde el primer día: **ML** (P1, P2, P4, P5), **web** (W1, W2, W3, W4) y **servidor** (S1). C0 las desbloquea a todas y va primero.

## Tareas que solo puede hacer el autor

| ID | Tarea | Bloquea |
|---|---|---|
| H1 | Cuenta de Kaggle, aceptar las reglas de la competencia Eedi, token en `~/.kaggle/kaggle.json` | P1 |
| H2 | Hecho como borrador: un modelo de lenguaje redactó el catálogo de 74 errores y la pauta; sin autoría humana ni revisión docente | P4 |
| H3 | Pendiente: recoger juicios docentes independientes y medir acuerdo (D5). La evaluación histórica usa etiquetas plata de modelos. | P4 |
| H4 | Hecho como borrador: las actividades de refuerzo las redactó un modelo; sin revisión docente | I1 |
| H5 | Resuelto: D1 a D6 cerradas en `diseno.md` | P3, I1 |
| H6 | Fuera del alcance: la demo vive en GitHub Pages y no se integra con matematicas.cl | — |

Un modelo puede proponer borradores para H2 y H4. No puede cerrarlos ni inventar etiquetas para H3: esas etiquetas son el dato con que se mide el proyecto.

## Calendario de referencia

| Cuándo | ML | Web y servidor | Autor |
|---|---|---|---|
| Fin de semana | C0, P1 | — | H1, D1 |
| Semana 1 | P2 | W1 | H2 |
| Semana 2 | P3 | W2 | H2, H3 |
| Semana 3 | — | W2, S1 | H3 |
| Semana 4 | P4 | W3 | H3 (repetición), H4 |
| Semana 5 | P5 | W3, W4 | H6 |
| Semana 6 | — | I1 | D2 |
| Semana 7 | — | I1, publicación | — |

## Estado

| ID | Estado | Rama | Modelo | Notas |
|---|---|---|---|---|
| C0 | hecho | main | Fable | validador en verde |
| P1 | hecho | main | Codex gpt-6-sol + Fable/Opus | afinado real: MAP@25 0,213 en partición 0 |
| P2 | hecho (7 corridas, no 15) | main | Opus | MAP@25 0,208 ± 0,008; ver docs/results/ |
| P3 | hecho | main | Opus + Codex gpt-6.2-sol | 138 preguntas en la partición versionada (42 de desarrollo, 96 de prueba). Los conteos de LaTeX y del verificador corresponden a una ejecución local con las guías. Véase `.claude/skills/verify-items/SKILL.md`. Montaje con mcpfs pendiente. |
| P4 | protocolo de umbrales implementado | main | Codex + Opus 5.5 | La [evaluación de umbrales](results/threshold-evaluation.md) separa calibración y prueba por preguntas y conserva el umbral provisional. Existe una [evaluación reservada en español con plata](results/es-plata.md). Falta evaluar con juicios docentes. |
| P5 | integrado | main | Codex | Proyecto uv independiente en `ml/export/`. Desde allí, `uv run --locked python ../scripts/export_artifacts.py …`, `uv run --locked python ../scripts/check_export_parity.py …` y `uv run --locked pytest`. Angular sirve el export seleccionado con `ARTIFACTS_DIR`. Véase el [plan P5](planes/2026-12-07-p5.md). |
| W1 | hecho | main | Sonnet | visto en navegador |
| W2 | ampliado | main | Codex | Historial local por categoría con selecciones y preguntas que ofrecían el error. Las respuestas antiguas quedan fuera del denominador. |
| W3 | ampliado | main | Codex | Abstención por candidato en el modelo local. El umbral se aplica de forma inclusiva a cada sugerencia. |
| W4 | hecho | main | Codex + Claude | PWA de producción con bundle inicial de 482,74 kB. En el sitio publicado, Chrome con perfil limpio completó práctica y diagnóstico con red y sin red, también con emulación de iPhone 13 (`web/scripts/check-live-mobile-offline.mjs`). Pendiente la prueba en un teléfono físico. |
| L1 | implementado | main | Codex | Local teacher judgments and anonymous JSON export. Independent labels and agreement remain unmeasured. |
| S1 | hecho | main | Codex gpt-6-luna + Fable | 17 casos de prueba. Prueba local con `npm run smoke` y un proveedor configurado, como Ollama. |
| I1 | demo pública desplegada | main | Codex + Claude | Variante `eedi` (CC BY-NC 4.0) en https://patriciofigueroa.github.io/mapa-errores-m1/ con pesos en Git LFS. La práctica se genera con 25 plantillas aleatorias que aplican errores del catálogo; ninguna persona es autora de las preguntas. El CI reproduce todo lo que no necesita datos de Eedi ni datos privados; [guía de reproducción](REPRODUCE.md). La prueba de un tercero en 30 minutos no se ha hecho. |
