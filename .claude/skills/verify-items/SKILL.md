---
name: verify-items
description: Check the Spanish question bank before trusting it - after editing a guide (guiaN.md), adding questions or changing keys, run the converter and the deterministic verifier and fix what it reports at the source.
---

# Verify the question bank

The verifier is code, not judgement: a key that disagrees with its solution, two identical
options, or a distractor that is mathematically the key are facts it reports, and you fix
them. Do not argue a finding away; if it is a false alarm, add a test that shows it and fix
the check.

## Steps

1. Rebuild the bank from the guides (they live outside the repository):

   ```powershell
   cd ml
   uv run python -m mapa_errores.guides --guides-dir "<folder with guiaN.md>" --out ..\data\es\private
   ```

2. Run the checks. `checks.json` holds the expected value of a key in SymPy syntax for the
   items the author has written one for:

   ```powershell
   uv run python -m mapa_errores.verify ..\data\es\private\items.json --checks ..\data\es\private\checks.json --seed-eval
   ```

3. Exit code 1 means at least one error. Fix the guide (the `.md` and its `.tex` source),
   never `bank.json`, and run again.

## Rules

- The output names items and letters only. Do not print or quote the text of test-split
  items (`data/es/split.json` rule: all of guide 1 plus questions 1, 6 and 11 are dev);
  reading them taints the Spanish evaluation.
- `data/es/private/` stays out of git until decision D1.
- `options_checked_as_math` is the coverage: options that are text, equations or two
  values are only checked as text. Say so when you report a clean run.
- `--seed-eval` recall measures the checks on known, seeded defects. It is not the rate of
  real defects caught; report it as what it is.
