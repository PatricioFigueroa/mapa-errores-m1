# Mapa de errores M1 model card

Mapa de errores M1 ranks explanations for distractors in multiple-choice math questions. It is a formative practice tool and a technical demonstration for Spanish-language PAES M1 material.

| Area | What produces the result | How to interpret it |
|---|---|---|
| **Practicar** and **Mi progreso** | Randomized question templates compute the right answer and apply a catalogue error to generate a distractor. | The label describes how that option was made. Progress counts selections out of the answered questions offering the error. An answer alone cannot reveal the student's reasoning. |
| **Diagnosticar** | An Eedi-tuned multilingual E5 encoder compares a distractor, correct answer and stem with the Spanish misconception catalogue. | A prediction is a hypothesis for a teacher to investigate. Similarity measures closeness to an embedded label and should never be read as a probability. |
| **Etiquetado docente** | A teacher independently chooses one or two catalogue errors, ambiguous, or outside catalogue for each distractor. | The app hides model rankings in this workflow. Revisions need to be collected and checked before they can be used to measure accuracy. |

## Model and data

| Field | Value |
|---|---|
| Base encoder | `intfloat/multilingual-e5-small`, 384 dimensions, [MIT](https://huggingface.co/intfloat/multilingual-e5-small) |
| Demo checkpoint | `all-seed0`, trained on all labelled Eedi examples |
| Training | Cached multiple-negatives ranking loss with mined hard negatives |
| Training corpus | English Eedi competition data, 4,370 labelled distractor pairs from 1,869 questions and 2,587 candidate misconceptions |
| Browser implementation | Quantized ONNX with WebAssembly in a Web Worker, cosine similarity to precomputed embeddings of catalogue entry names |
| Spanish demo catalogue | 74 AI-drafted entries and activities that still await teacher review |
| Demo licence | Eedi-tuned weights under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0), distributed through Git LFS and the demo without advertising. Competition data remain outside Git. |

Jules King, L Burleigh, Simon Woodhead, Panagiota Kon, Perpetual Baffour, Scott Crossley, Walter Reade, and Maggie Demkin are credited for *Eedi – Mining Misconceptions in Mathematics* (2024). [Competition and citation](https://www.kaggle.com/competitions/eedi-mining-misconceptions-in-mathematics/overview/abstract).

## Abstention and evaluation

The shipped cutoff is 0.32 cosine similarity. The browser shows up to three ranked hypotheses per distractor, and each displayed score must meet the cutoff. With no qualifying hypothesis it displays «Sin diagnóstico claro». The cutoff is provisional. The evaluation script can select a cutoff on calibration questions that meet a prespecified target for supported precision and minimum judged coverage. It then evaluates that single cutoff on separate held-out questions and reports the fixed 0.32 baseline. The protocol defines the denominators for coverage and accuracy. [Threshold evaluation and reproduction](results/threshold-evaluation.md).

| Evaluation | Reference | Main result |
|---|---|---|
| Spanish retrieval on 66 reserved distractors | Model consensus (silver labels) | 23% top-1 and 59% recall@5 for tuned E5, below the 60% top-1 target. [Spanish evaluation](results/es-plata.md) |
| English retrieval across folds | Eedi competition labels | 0.208 ± 0.008 MAP@25 after fine-tuning, up from 0.061 ± 0.008 using base E5. [English retrieval results](results/README.md) |
| English end-to-end subset of 375 questions | One labelled Eedi distractor per question | 9.3% top-1 for tuned E5. A separate single-call selector scored 23.2% (+13.9 percentage points, 95% CI +9.7 to +18.0). The browser runs E5 by itself. [End-to-end Eedi report](results/eedi-e2e.md) |
| Spanish retrieval against teacher labels | Independently collected teacher judgments | Accuracy remains unmeasured. |

The English cross-validation holds out entire questions, grouping identical stems. Each baseline ran on five folds. The tuned model ran on five folds with seed 0 and twice more on fold 0. Scores are mean ± standard deviation. The end-to-end comparison uses held-out data from fold 0 and groups the selector's candidates by area, a documented departure from its preregistration. [English evaluation and reproduction](results/README.md).

| English method | MAP@25 | Recall@25 | Top-1 | MAP@25, unseen misconceptions |
|---|---:|---:|---:|---:|
| Frequency prior | 0.029 ± 0.011 | 0.115 ± 0.024 | 0.012 ± 0.008 | 0.000 ± 0.000 |
| BM25 | 0.062 ± 0.013 | 0.200 ± 0.024 | 0.030 ± 0.011 | 0.097 ± 0.029 |
| Base E5 | 0.061 ± 0.008 | 0.203 ± 0.017 | 0.030 ± 0.009 | 0.090 ± 0.020 |
| Eedi-tuned E5 | 0.208 ± 0.008 | 0.585 ± 0.018 | 0.109 ± 0.011 | 0.192 ± 0.020 |

## Practical limits

- The Spanish evidence measures agreement with model consensus on a small reserved sample. The draft catalogue can miss an explanation, especially for topics with incomplete coverage. Several explanations can also fit the same distractor.
- No student study has validated the practice error map. Its counts support review and exercise selection. They cannot establish mastery, diagnose a student's thinking or support grading decisions.
- The local labeling tool supplies a collection workflow. A teacher-label study still needs independent judgments, a fixed split and a check of agreement. The anonymous export includes question text, so use original or authorized material free of personal information and keep the JSON outside Git.
- Student answers, teacher judgments and teacher-entered counts stay in the browser. The optional server, if configured, receives question text only for the requested structuring or reinforcement feature. The public demo and independent labeling workflow require no API key.

The [publication decisions](diseno.md#9-decisiones-abiertas-del-autor) cover the original guide material, DEMRE exclusion, licence, and remaining evaluation work.
