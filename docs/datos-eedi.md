# Eedi data: shape and counts

Downloaded on 2026-11-29 from the Kaggle competition "Eedi - Mining Misconceptions in Mathematics" (CC BY-NC 4.0; files are never committed). Only counts appear here.

| Item | Count |
|---|---|
| Questions in `train.csv` | 1,869 |
| Labelled distractors (training pairs) | 4,370 |
| Distractors without a misconception label | 1,237 |
| Misconceptions in the catalogue | 2,587 |
| Misconceptions used at least once | 1,604 |
| Misconceptions used exactly once | 747 |
| Misconceptions never used | 983 |
| Duplicate misconception names | 0 |

- The columns match what `ml/src/mapa_errores/data.py` expects; `train.csv` also carries `ConstructId` and `SubjectId`, which the loader ignores.
- Math notation: inline `\( … \)` (2,952 occurrences in question texts), display `\[ … \]` (178), `$` almost never (4). The web app writes `$ … $`, so decision D8 (normalise notation before encoding) stays open for the Spanish phase.
- `test.csv` is the competition's tiny public placeholder and is not used.
