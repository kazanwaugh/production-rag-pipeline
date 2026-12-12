"""Reuse Week 5 embedding and chunking with a persistent FAISS index per corpus."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import faiss
import numpy as np

from .chunking import StructureAwareChunker, load_corpus
from .indexer import MODEL, REVISION, MiniLM, VectorIndex
from .schemas import RetrievedChunk

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.getenv("RAG_CACHE_DIR", str(ROOT / ".model-cache")))
K1 = 20


class DenseRetriever:
    def __init__(self, docs: Path = ROOT / "docs", cache: Path = CACHE) -> None:
        self.encoder = MiniLM(cache / "bi")
        records = load_corpus(docs)
        chunker = StructureAwareChunker(self.encoder.tokenizer)
        chunks = [chunk for doc in records for chunk in chunker.split(doc)]
        fingerprint = hashlib.sha256(f"{MODEL}:{REVISION}:heading-v1".encode())
        for doc in records:
            fingerprint.update(hashlib.sha256(doc.path.encode() + b"\0" + doc.text.encode()).digest())
        index_path = cache / f"index-{fingerprint.hexdigest()}.faiss"
        self.index = None
        if index_path.is_file():
            try:
                stored = faiss.read_index(str(index_path))
                if stored.ntotal == len(chunks) and stored.d == 384 and hasattr(stored, "hnsw"):
                    self.index = stored
            except RuntimeError:
                pass
        if self.index is None:
            vectors = self.encoder.encode([chunk.content for chunk in chunks])
            self.index = VectorIndex(chunks, vectors).index
            with NamedTemporaryFile(dir=cache, prefix="index-", delete=False) as temp:
                pending = Path(temp.name)
            try:
                faiss.write_index(self.index, str(pending))
                pending.replace(index_path)
            finally:
                pending.unlink(missing_ok=True)
        self.index.hnsw.efSearch = 64
        self.chunks = chunks

    def retrieve(self, query: str, k: int = K1) -> list[RetrievedChunk]:
        embedded = self.encoder.encode([query])
        scores, ids = self.index.search(embedded, min(k, len(self.chunks)))
        results = []
        for score, idx in zip(scores[0], ids[0], strict=True):
            if idx < 0:
                continue
            chunk = self.chunks[idx]
            results.append(RetrievedChunk(
                chunk_id=chunk.chunk_id, content=chunk.content, score=float(np.clip(score, -1, 1)),
                source="internal_doc", title=chunk.parent_doc, stage1_rank=len(results) + 1,
            ))
        return results
