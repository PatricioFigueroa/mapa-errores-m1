# Mapa de errores M1 model card

Mapa de errores M1 uses a 384-dimensional `intfloat/multilingual-e5-small` encoder to rank misconceptions for incorrect answers to multiple-choice mathematics questions. It embeds the selected distractor, correct option and question as a query, then compares it with embedded catalogue names by cosine similarity. The browser uses a quantized ONNX export with WebAssembly in a Web Worker. The student quiz uses precomputed distractor tags and keeps answers on the device.

## Training data and licence

The `eedi` variant fine-tunes the MIT-licensed multilingual E5 base encoder on the English Eedi competition data with cached multiple-negatives ranking loss and mined hard negatives. The labelled data contain 4,370 distractor pairs from 1,869 questions and the full catalogue has 2,587 misconceptions. The Eedi data and the weights tuned on it are treated as [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The project stores the competition materials outside Git. The quantized ONNX export of the demo weights is kept in Git LFS under `demo-artifacts/model/` and served with the public demo. The public demo uses the Eedi-tuned weights under CC BY-NC 4.0; the base encoder itself is [MIT-licensed](https://huggingface.co/intfloat/multilingual-e5-small).

The Kaggle citation credits Jules King, L Burleigh, Simon Woodhead, Panagiota Kon, Perpetual Baffour, Scott Crossley, Walter Reade, and Maggie Demkin for *Eedi – Mining Misconceptions in Mathematics* (2024). [Competition and citation](https://www.kaggle.com/competitions/eedi-mining-misconceptions-in-mathematics/overview/abstract).

## Reported evaluation

The English retrieval evaluation holds out entire questions and groups identical stems. Scores are mean ± standard deviation. Each baseline ran on five folds. The fine-tuned model ran on five folds with seed 0 and twice more on fold 0. [Full retrieval results and reproduction command](results/README.md).

| Method | MAP@25 | Recall@25 | Top-1 | MAP@25, unseen |
|---|---:|---:|---:|---:|
| Frequency prior | 0.029 ± 0.011 | 0.115 ± 0.024 | 0.012 ± 0.008 | 0.000 ± 0.000 |
| BM25 | 0.062 ± 0.013 | 0.200 ± 0.024 | 0.030 ± 0.011 | 0.097 ± 0.029 |
| Base E5 | 0.061 ± 0.008 | 0.203 ± 0.017 | 0.030 ± 0.009 | 0.090 ± 0.020 |
| Eedi-tuned E5 | 0.208 ± 0.008 | 0.585 ± 0.018 | 0.109 ± 0.011 | 0.192 ± 0.020 |

On a 375-question held-out subset with the full catalogue, the tuned retriever scored 9.3% top-1 and placed the reference label in its top 25 on 55.5% of questions. A separate single-call selector achieved 23.2%, an increase of 13.9 percentage points (95% CI 9.7 to 18.0). The selector saw candidates grouped by area, a documented departure from the preregistration. These experiments used held-out training splits. The `all-seed0` demo checkpoint was fit on all labelled Eedi data and the selector is outside this browser export. [End-to-end Eedi report](results/eedi-e2e.md).

## Intended use and limits

Teachers can use the ranked suggestions to consider possible explanations for distractors and select follow-up practice. Students can use the error map to review patterns in their answers. An individual answer can have several plausible explanations, and a catalogue can omit the one that applies. The app can abstain at a provisional cosine threshold. The error map has yet to be validated with students and should be used for formative practice.

The [Spanish silver-label evaluation](results/es-plata.md) reports that the Eedi-tuned retriever’s first suggestion agreed with the model-generated silver-label consensus on 23% of 66 reserved distractors. This is not teacher-validated accuracy. Accuracy against teacher labels and coverage at the proposed operating point remain unmeasured. A separate experimental selector was evaluated in that report; it is not part of the browser retriever. The browser draws practice questions from randomized templates, computes their correct answers and distractors, and tags distractors using the catalogue errors applied to construct them. A language model drafted the 74 catalogue entries and their activities; no human authored or teacher reviewed those drafts.

## Open release decisions

- **D1** is resolved. Claude generated the guide questions at the project owner's request, with explicit instructions to write original items and to use an official PAES M1 test only as a style reference. No item copies that test. The demo's practice questions are generated in the browser from randomised templates.
- **D2** covers which weights may be served publicly. The project owner chose the Eedi-tuned `eedi` variant for the public demo, distributed under CC BY-NC 4.0 with the attribution above, without advertising or commercial use. [Design decisions](diseno.md#9-decisiones-de-publicación).
- **D3** needs no DEMRE authorisation: nothing from DEMRE is used.
- **D4**: the 60% top-1 teacher-usefulness bar is not met, so this is a technical demo.
- **D5**: teacher labelling and a second teacher are out of scope.
- **D6**: the repository name and English code are kept.
