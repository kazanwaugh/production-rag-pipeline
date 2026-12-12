import pytest

from src.reranker import confidence, needs_web, sigmoid
from src.schemas import RetrievedChunk


@pytest.mark.parametrize("logit, expected", [(-3, 0.0474259), (0, 0.5), (3, 0.9525741)])
def test_sigmoid_normalizes_logits(logit, expected):
    score = sigmoid(logit)
    assert 0 < score < 1
    assert score == pytest.approx(expected)


def test_sigmoid_large_magnitude_does_not_overflow():
    assert sigmoid(-1000) == 0
    assert sigmoid(1000) == 1


def test_threshold_gates_normalized_scores():
    def candidate(score):
        return RetrievedChunk(chunk_id="a", content="sample", source="internal_doc",
                              score=0.91, rerank_score=score)

    assert needs_web(confidence([candidate(0.42)]), 0.55)
    assert not needs_web(confidence([candidate(0.81)]), 0.55)
    assert not needs_web(0.55, 0.55)
    assert needs_web(0, 0, has_evidence=False)
