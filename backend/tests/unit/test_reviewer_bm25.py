"""Checks for evaluation-only lexical baseline, not application search."""

import importlib.util
from pathlib import Path

path = Path(__file__).resolve().parents[3] / "scripts/evaluate_reviewer_comparison.py"
spec = importlib.util.spec_from_file_location("reviewer_comparison", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def doc(key, text):
    return dict(chunk_id=key, title="", locator="", text=text)


def test_no_lexical_matches_do_not_return_arbitrary_documents():
    search = module.BM25([doc("a", "milk food"), doc("b", "fruit juice")])
    assert search.search("сүү") == []


def test_relevance_length_and_deterministic_ties():
    search = module.BM25([doc("c", "milk " + "food " * 50), doc("b", "milk"), doc("a", "milk")])
    assert [d["chunk_id"] for d in search.search("MILK")] == ["a", "b", "c"]


def test_known_bm25_singleton_and_metric_ranks():
    import math

    hit = module.BM25([doc("a", "milk")]).search("milk")[0]
    assert abs(hit["score"] - math.log(4 / 3)) < 1e-10
    result = module.metrics(
        {"relevant": [{"url": "u", "locator": "l"}]},
        [{"source_url": "x", "locator": "l"}, {"source_url": "u", "locator": "l"}],
    )
    assert result == {"recall": 1, "mrr": 0.5}
