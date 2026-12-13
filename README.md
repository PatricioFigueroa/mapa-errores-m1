# Mapa de errores M1

[![CI](https://github.com/PatricioFigueroa/mapa-errores-m1/actions/workflows/ci.yml/badge.svg)](https://github.com/PatricioFigueroa/mapa-errores-m1/actions/workflows/ci.yml)

**Work in progress.** A tool that explains *why* a multiple-choice math answer is wrong, not just *that* it is wrong.

**Technical demo:** [try the live app](https://patriciofigueroa.github.io/mapa-errores-m1/). It demonstrates the Eedi-tuned model and is for non-commercial use under CC BY-NC 4.0.

A wrong option can suggest how a student approached a question. Picking $\frac{2}{5}$ for $\frac{1}{2}+\frac{1}{3}$ could mean the student added numerators and denominators separately. This project trains a small retrieval model to map each wrong option to the misconception most likely behind it, and builds two faces on top of it, in Spanish, for the Chilean university admission test (PAES M1):

- **Student:** answer a short quiz and get an *error map*, the misconceptions that best explain your wrong answers across questions, with practice aimed at each one.
- **Teacher:** paste your own question and see, for each wrong option, the most likely misconceptions from a fixed catalogue.

Diagnoses are always presented as hypotheses, never as certainties.

## How it works

```
ml/ (Python)  --builds-->  static artifacts  --read by-->  web/ (Angular + Ionic)
                           (contracts/)                      |  optional
                                                             v
                                                        server/ (Express) --> LLM
```

- **`ml/`**: fine-tunes `intfloat/multilingual-e5-small` as a retriever (wrong answer + correct answer + question, matched to a misconception name) with `sentence-transformers` and a cached multiple-negatives ranking loss, using the Eedi "Mining Misconceptions in Mathematics" data (English). Evaluation splits by question to avoid leakage and reports seen and unseen misconceptions separately, against frequency, BM25 and zero-shot baselines.
- **`contracts/`**: JSON Schemas for the artifacts (`catalog.json`, `bank.json`, `manifest.json`) plus a validator that also checks the binary `catalog.f32` embeddings. The only interface between `ml/` and `web/`.
- **`web/`**: runs the model **in the browser** (ONNX, `transformers.js`, Web Worker), so no GPU or paid API is needed and student answers never leave the device. It accepts fixture artifacts or an export from `ml/export/`. Math is rendered with KaTeX.
- **`server/`**: a stateless Express service for two optional LLM features (turning pasted text into a structured question, drafting a reinforcement exercise), with rate limits, schema-validated output and graceful fallback. Works with any OpenAI-compatible endpoint, including a local Ollama model.

The full design (in Spanish) is in [`docs/diseno.md`](docs/diseno.md); the work plan in [`docs/plan-maestro.md`](docs/plan-maestro.md) and the step-by-step roadmap in [`docs/hoja-de-ruta.md`](docs/hoja-de-ruta.md).

## Status

| Part | State |
|---|---|
| Artifact contracts and fixtures | Done; validator passes |
| `ml/` metrics, data loader, leakage-safe folds, retrievers, fine-tuning, CLI | Done; trained and evaluated on the Eedi data (see below) |
| `server/` | Done. 17 test cases. Run `npm run smoke` from `server/` with a configured provider such as Ollama. |
| `web/` skeleton, student face, teacher face | Implemented. Lint, build, 44 Angular tests and five script tests pass. |
| Spanish misconception catalogue | 74-entry AI draft; no human author or teacher review |
| Spanish question bank | 138 usable questions from Claude-generated study guides, split into 42 development and 96 reserved questions. No teacher validation. |
| Spanish silver-label evaluation | The Eedi-tuned retriever's first suggestion agreed with the silver-label consensus on 23% of 66 reserved distractors. Accuracy against teacher labels and coverage at the proposed operating point are unmeasured. See the [silver-label evaluation](docs/results/es-plata.md). |
| Eedi reranker benchmark | In the [held-out Eedi comparison](docs/results/eedi-e2e.md), the fine-tuned retriever scored 9.3% top-1 and a separate single-call selector scored 23.2% (+13.9 percentage points). The selector is experimental and is not part of the browser retriever. See the [pre-registration](docs/results/preregistro-eedi-e2e.md) and [conditional pilot](docs/results/bench-piloto.md). |
| In-browser model export, PWA, deployment | Export integrated. PWA implemented. Public demo on GitHub Pages. |

Result on the Eedi data, cross-validated over 5 folds (839 to 894 held-out pairs each, 2,587 candidate misconceptions): fine-tuning raises MAP@25 from 0.061 ± 0.008 (zero-shot) to 0.208 ± 0.008, and from 0.090 to 0.192 on misconceptions never seen in training; BM25 scores 0.062, level with zero-shot e5. The [retrieval table](docs/results/README.md) can be rebuilt from the committed JSONs with `python ml/scripts/report.py --results docs/results`. See [REPRODUCE.md](docs/REPRODUCE.md) for reproducible commands and evaluation limits.

## Run it

```bash
# contracts
uv run contracts/validate.py

# ML (Python 3.12, uv)
(cd ml && uv sync && uv run pytest -m "not slow")

# server (Node 24)
(cd server && npm ci && npm test)

# web app with fixture data, at http://localhost:4200
(cd web && npm ci && npm start)
```

Training needs the Eedi competition data, which cannot be redistributed: `ml/scripts/download_eedi.py` fetches it with your own Kaggle credentials.

## Demo

Practice questions are drawn in the browser from randomized templates in [`web/src/app/core/templates.ts`](web/src/app/core/templates.ts). Each draw picks new numbers, computes the correct answer and distractors, and assigns tags from the errors used to construct them. A language model drafted the 74 Spanish catalogue entries and their activities; no human authored or teacher reviewed them. This is a technical demo, and teacher review is out of scope for this version.

Build the demo locally with the invented fixture questions and the draft Spanish catalogue. The production build supports offline use after the relevant files have been cached. See the [local build and offline test commands](docs/planes/2026-12-08-w4-i1.md) and the [model card](docs/model-card.md).

## Data and licences

- Code: MIT (see [`LICENSE`](LICENSE)).
- The Eedi competition data and any weights trained on it are CC BY-NC 4.0. The data are never committed here. The only weights in the repository are the quantized ONNX demo model in `demo-artifacts/model/` (Git LFS), which keeps that non-commercial licence, not MIT. The CSV files under `ml/tests/fixtures/eedi/` are a handful of invented rows that only mimic the file layout, so tests can run without the real data.
- Official PAES test items (DEMRE) are not used: their terms forbid using them to train or improve AI models without written permission.
- The Spanish guides were generated by Claude at the owner's request. The browser practice questions are generated from randomized templates.
