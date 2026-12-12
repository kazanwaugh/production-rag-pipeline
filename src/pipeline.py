"""Orchestrate rewriting, candidate retrieval, reranking and evidence routing."""
from time import perf_counter
from typing import Protocol

from .generator import GroundedGenerator
from .reranker import K2, confidence, needs_web
from .retriever import K1
from .rewriter import QueryRewriter
from .schemas import RAGResponse, RetrievedChunk
from .web_fallback import WebUnavailable


class Retriever(Protocol):
    def retrieve(self, query: str, k: int) -> list[RetrievedChunk]: ...


class Reranker(Protocol):
    def rank(self, query: str, candidates: list[RetrievedChunk], k: int) -> list[RetrievedChunk]: ...


class Search(Protocol):
    provider: str

    def search(self, query: str) -> list[RetrievedChunk]: ...


class Pipeline:
    def __init__(self, rewriter: QueryRewriter, retriever: Retriever, reranker: Reranker,
                 web: Search, generator: GroundedGenerator, threshold: float) -> None:
        if not 0 <= threshold <= 1:
            raise ValueError("Confidence threshold must be between 0 and 1.")
        self.rewriter, self.retriever, self.reranker = rewriter, retriever, reranker
        self.web, self.generator, self.threshold = web, generator, threshold

    def run(self, query: str, history: list[str] | None = None) -> RAGResponse:
        whole = start = perf_counter()
        times = {}
        transformed, rewrite_mode = self.rewriter.rewrite(query, history or [])
        times["Rewrite"] = (perf_counter() - start) * 1000
        start = perf_counter()
        candidates = self.retriever.retrieve(transformed, K1)
        times["Dense retrieval"] = (perf_counter() - start) * 1000
        start = perf_counter()
        reranked = self.reranker.rank(transformed, candidates, K2)
        times["Rerank"] = (perf_counter() - start) * 1000
        score = confidence(reranked)
        route = "WEB_FALLBACK" if needs_web(score, self.threshold, has_evidence=bool(reranked)) else "INTERNAL_RAG"
        warnings = []
        evidence = [row for row in reranked if (row.rerank_score or 0) >= self.threshold]
        if route == "WEB_FALLBACK":
            start = perf_counter()
            try:
                evidence = self.web.search(transformed)
            except WebUnavailable as exc:
                evidence = []
                warnings.append(str(exc))
            times["Live web search"] = (perf_counter() - start) * 1000
        start = perf_counter()
        answer, citations, mode = self.generator.generate(transformed, evidence)
        times["Answer"] = (perf_counter() - start) * 1000
        times["Total"] = (perf_counter() - whole) * 1000
        return RAGResponse(
            answer=answer, citations=citations, route_taken=route, confidence_score=score,
            transformed_query=transformed, threshold=self.threshold, stage1=candidates, stage2=reranked,
            evidence=evidence, warnings=warnings, timings_ms=times, generation_mode=mode,
            rewrite_mode=rewrite_mode, web_provider=self.web.provider if route == "WEB_FALLBACK" else None,
        )
