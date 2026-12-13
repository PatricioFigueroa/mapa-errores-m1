# Results on the Eedi data (English)

Task: rank the 2,587 misconceptions of the Eedi catalogue for each labelled wrong answer (4,370 pairs from 1,869 questions). Metrics are computed on held-out questions; the split groups identical question texts so the same question never appears in both training and test (five folds of 839 to 894 pairs). "Unseen" means the correct misconception never appears in that fold's training pairs.

| Method | Runs | map25 | recall25 | top1 | mrr | map25_seen | map25_unseen |
|---|---|---|---|---|---|---|---|
| Frequency prior | 5 | 0.029 ± 0.011 | 0.115 ± 0.024 | 0.012 ± 0.008 | 0.029 ± 0.011 | 0.040 ± 0.016 | 0.000 ± 0.000 |
| BM25 | 5 | 0.062 ± 0.013 | 0.200 ± 0.024 | 0.030 ± 0.011 | 0.062 ± 0.013 | 0.049 ± 0.011 | 0.097 ± 0.029 |
| e5-small, zero-shot | 5 | 0.061 ± 0.008 | 0.203 ± 0.017 | 0.030 ± 0.009 | 0.061 ± 0.008 | 0.050 ± 0.007 | 0.090 ± 0.020 |
| e5-small, fine-tuned | 7 | 0.208 ± 0.008 | 0.585 ± 0.018 | 0.109 ± 0.011 | 0.208 ± 0.008 | 0.214 ± 0.010 | 0.192 ± 0.020 |

- Values are mean ± standard deviation over runs. Baselines: one run per fold, folds 0 to 4. Fine-tuned: folds 0 to 4 with seed 0, plus seeds 1 and 2 on fold 0 (7 runs). A full 5 × 3 grid was skipped to limit training time. The seven recorded runs took 23.4–32.4 minutes each on a GTX 1650 (4 GB).
- Fine-tuning: `intfloat/multilingual-e5-small`, cached multiple-negatives ranking loss, 2 mined hard negatives per pair, batch 32, 3 epochs, learning rate 2e-5, fp16, max sequence length 192. Peak GPU memory about 2.6 GB.
- BM25 was re-run on 2026-12-07 after a fix: it used to score the labels of the e5 query template ("Wrong answer:", "Question:") as words, which favoured catalogue names that mention answers or questions. Its MAP@25 went from 0.056 to 0.062; the other rows are unchanged.
- From the repository root, run `python ml/scripts/report.py --results docs/results` to rebuild the table from the committed JSONs.
- The Eedi competition data are not in this repository. The Eedi-tuned demo weights are distributed from Git LFS under `demo-artifacts/model/` under CC BY-NC 4.0. The Spanish pilot uses model-generated silver labels; teacher validation has not been performed, and accuracy against teacher labels remains unmeasured.
