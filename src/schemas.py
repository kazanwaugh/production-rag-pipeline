"""Typed evidence, rank telemetry and response state."""
from typing import Literal

from pydantic import BaseModel, Field


class RetrievedChunk(BaseModel):
    chunk_id: str
    content: str
    score: float
    source: Literal["internal_doc", "web"]
    title: str = ""
    url: str | None = None
    stage1_rank: int | None = None
    rerank_logit: float | None = None
    rerank_score: float | None = None


class RAGResponse(BaseModel):
    answer: str
    citations: list[str]
    route_taken: Literal["INTERNAL_RAG", "WEB_FALLBACK"]
    confidence_score: float = Field(ge=0, le=1)
    transformed_query: str
    threshold: float
    stage1: list[RetrievedChunk]
    stage2: list[RetrievedChunk]
    evidence: list[RetrievedChunk]
    timings_ms: dict[str, float]
    generation_mode: str
    rewrite_mode: str
    web_provider: str | None = None
    warnings: list[str] = Field(default_factory=list)
