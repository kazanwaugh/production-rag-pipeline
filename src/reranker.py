"""True joint query/passage inference and sigmoid confidence gating."""
import math
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

from .indexer import ensure_assets
from .schemas import RetrievedChunk

MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"
REVISION = "7e04a311ff05454833e7ff491d0f33c461c7e181"
ASSETS = {
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    "onnx/model.onnx": "5d3e70fd0c9ff14b9b5169a51e957b7a9c74897afd0a35ce4bd318150c1d4d4a",
}
K2 = 5


def sigmoid(logit: float) -> float:
    if not math.isfinite(logit):
        raise ValueError("Cross-encoder logit must be finite.")
    if logit >= 0:
        return 1 / (1 + math.exp(-logit))
    exp = math.exp(logit)
    return exp / (1 + exp)


def confidence(ranked: list[RetrievedChunk]) -> float:
    return max((chunk.rerank_score or 0 for chunk in ranked), default=0.0)


def needs_web(score: float, threshold: float, *, has_evidence: bool = True) -> bool:
    return not has_evidence or score < threshold


class CrossEncoder:
    def __init__(self, cache: Path) -> None:
        ensure_assets(cache, MODEL, REVISION, ASSETS)
        self.tokenizer = Tokenizer.from_file(str(cache / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=512, strategy="longest_first")
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("[PAD]"), pad_token="[PAD]")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(cache / "model.onnx"), sess_options=options,
                                            providers=["CPUExecutionProvider"])
        self.input_names = {item.name for item in self.session.get_inputs()}

    def rank(self, query: str, candidates: list[RetrievedChunk], k: int = K2) -> list[RetrievedChunk]:
        scored = []
        for start in range(0, len(candidates), 8):
            batch = candidates[start:start + 8]
            tokens = self.tokenizer.encode_batch([(query, row.content) for row in batch])
            feed = {
                name: np.array([getattr(token, attr) for token in tokens], dtype=np.int64)
                for name, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                   ("token_type_ids", "type_ids"))
                if name in self.input_names
            }
            logits = self.session.run(None, feed)[0].reshape(-1)
            for row, value in zip(batch, logits, strict=True):
                logit = float(value)
                scored.append(row.model_copy(update={"rerank_logit": logit, "rerank_score": sigmoid(logit)}))
        return sorted(scored, key=lambda row: (-(row.rerank_logit or 0), row.chunk_id))[:k]
