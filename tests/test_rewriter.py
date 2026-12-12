import pytest

from src.llm import ModelUnavailable
from src.rewriter import QueryRewriter


def test_conversational_pronoun_resolution():
    result, mode = QueryRewriter().rewrite("What are its system requirements?", ["Kubernetes Worker Nodes"])
    assert "Kubernetes Worker Nodes" in result
    assert "contextual" in mode


def test_blank_queries_rejected():
    with pytest.raises(ValueError, match="non-empty"):
        QueryRewriter().rewrite(" \t ", [])


def test_provider_timeout_uses_local_rewrite():
    class FailedModel:
        def complete(self, *args, **kwargs):
            raise ModelUnavailable("timeout")

    result, mode = QueryRewriter(FailedModel()).rewrite("Can it use --simulate?", ["StageSignal CLI"])
    assert "--simulate" in result and "StageSignal CLI" in result
    assert mode == "Local contextual rewrite"


def test_provider_cannot_drop_exact_identifier():
    class ChangesFlag:
        def complete(self, *args, **kwargs):
            return '{"query":"Can the StageSignal CLI use dry run?"}'

    result, _ = QueryRewriter(ChangesFlag()).rewrite("Can it use --simulate?", ["StageSignal CLI"])
    assert "--simulate" in result
