import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from report import collect, render


def test_report_aggregates_baselines_and_finetuned(tmp_path):
    base = {"map25": 0.2, "recall25": 0.5, "top1": 0.1, "mrr": 0.2, "map25_seen": 0.3, "map25_unseen": 0.1}
    (tmp_path / "baselines-fold0.json").write_text(json.dumps({"bm25": base}))
    (tmp_path / "baselines-fold1.json").write_text(json.dumps({"bm25": {**base, "map25": 0.4}}))
    (tmp_path / "finetuned-fold0-seed0.json").write_text(json.dumps({**base, "map25": 0.5, "map25_unseen": None}))
    runs = collect(tmp_path)
    table = render(runs)
    assert len(runs["bm25"]) == 2 and len(runs["finetuned"]) == 1
    assert "| BM25 | 2 | 0.300 ± 0.141 |" in table
    assert "| e5-small, fine-tuned | 1 | 0.500 |" in table
    assert table.rstrip().endswith("| — |")
