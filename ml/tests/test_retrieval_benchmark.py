import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mapa_errores.retrieval_benchmark import (
    pairwise_parity,
    peak_resident_bytes,
    prediction_rows,
    timed_rankings,
)


def test_backend_timer_records_one_first_query_and_all_warm_repeats():
    calls = []

    def encode(texts):
        calls.extend(texts)
        return np.array([[1.0, 0.0] if texts[0] == "A" else [0.0, 1.0]])

    measurements, scores = timed_rankings(encode, ["A", "B"], np.eye(2), 3)
    assert calls == ["A", "A", "B", "A", "B", "A", "B"]
    assert measurements["warm_query_samples"] == 6
    assert 0 <= measurements["warm_query_ms_p50"] <= measurements["warm_query_ms_p95"]
    assert np.array_equal(scores, np.eye(2))
    assert peak_resident_bytes() > 0


def test_prediction_rows_include_every_score_in_ranked_catalogue_order():
    rows = prediction_rows(
        np.array([[0.2, -0.3, 0.6], [0.4, 0.4, 0.1]]),
        ["E001", "E002", "E003"],
        [("alfa", "D"), ("beta", "B")],
    )
    assert rows == [
        {
            "question_id": "alfa", "option": "D",
            "ranking": ["E003", "E001", "E002"], "scores": [0.6, 0.2, -0.3],
        },
        {
            "question_id": "beta", "option": "B",
            "ranking": ["E001", "E002", "E003"], "scores": [0.4, 0.4, 0.1],
        },
    ]


def test_pairwise_parity_counts_shape_matches_and_boundary_crossings():
    pytorch = np.array([[0.6, 0.7], [0.3, 0.2]])
    fp32 = np.array([[0.7, 0.6], [0.4, 0.2]])
    quantized = np.array([[0.69, 0.61], [0.4, 0.2]])
    result = pairwise_parity({"pytorch": pytorch, "fp32": fp32, "quantized": quantized}, 0.4)
    assert len(result) == 3
    assert result[0]["k"] == 2
    assert result[0]["same_top1"] == 1
    assert result[0]["same_top_k_set"] == 2
    assert result[0]["same_top_k_order"] == 1
    assert result[0]["abstention_decisions_changed_at_threshold"] == 1
    assert result[2]["same_top1"] == 2
    assert result[2]["abstention_decisions_changed_at_threshold"] == 0
    assert pairwise_parity({"quantized": quantized}, 0.4) == []
