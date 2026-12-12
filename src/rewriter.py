"""Resolve follow-ups and retain exact identifiers when the rewrite is unsafe."""
import json
import re

from .llm import ModelUnavailable, TextModel

FILLER = re.compile(r"^(?:hi[,.!]?\s+|please\s+|quick question[: ,]+)+", re.I)
PRONOUN = re.compile(r"\b(?:its|it|that|those|them|their|this)\b", re.I)
EXACT = re.compile(r"`([^`]+)`|(?<!\w)(--[\w-]+|[A-Z][A-Z0-9]+-[\w.-]+|[\w]+_[\w_]+|v?\d+(?:\.\d+)+)(?!\w)")
TOPIC = re.compile(r"^(?:(?:tell me about|explain|what are|what is|how do we use|how do i use)\s+)", re.I)


class QueryRewriter:
    def __init__(self, model: TextModel | None = None) -> None:
        self.model = model

    def rewrite(self, query: str, history: list[str]) -> tuple[str, str]:
        cleaned = FILLER.sub("", " ".join(query.split())).strip()
        if not cleaned:
            raise ValueError("Enter a non-empty question.")
        cleaned = cleaned[:700]
        prior = [item[:450] for item in history[-3:] if item.strip()]
        if not prior or not PRONOUN.search(cleaned):
            return cleaned, "Cleaned query"
        if self.model:
            try:
                raw = self.model.complete(
                    "Return a JSON object with a single query string. Resolve references using the prior questions. "
                    "Preserve exact flags, identifiers, version numbers and the original intent. Do not answer.",
                    {"question": cleaned, "prior_questions": prior}, timeout=5.0,
                )
                result = json.loads(raw)["query"]
                required = [a or b for a, b in EXACT.findall(cleaned)]
                if isinstance(result, str) and 0 < len(result.strip()) <= 700 and all(
                    token in result for token in required
                ):
                    return result.strip(), "LLM contextual rewrite"
            except (ModelUnavailable, ValueError, KeyError, TypeError):
                pass
        topic = TOPIC.sub("", prior[-1].strip()).strip(" ?.!")[:220]
        if not topic:
            return cleaned, "Original query"
        return f"{cleaned} Topic: {topic}"[:700], "Local contextual rewrite"
