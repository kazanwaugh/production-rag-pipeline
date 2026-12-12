"""StageSignal interactive pipeline inspector."""
import json
import os

from dotenv import load_dotenv
import streamlit as st

from src.calibrate import OUT
from src.generator import GroundedGenerator
from src.llm import OllamaModel, OpenAIModel
from src.pipeline import Pipeline
from src.reranker import CrossEncoder
from src.retriever import CACHE, DenseRetriever
from src.rewriter import QueryRewriter
from src.web_fallback import WebSearch

INTERNAL = "What percentage of traffic does a StageSignal staging canary deployment start with?"
FOLLOWUP = "What are its system requirements?"
WEB = "What is the orbital period of Neptune around the Sun?"
load_dotenv()


@st.cache_resource
def create_pipeline() -> Pipeline:
    key = os.getenv("OPENAI_API_KEY", "").strip()
    model = OpenAIModel(key, os.getenv("OPENAI_MODEL", "gpt-4o-mini")) if key else None
    ollama = os.getenv("RAG_OLLAMA_MODEL", "").strip()
    if not model and ollama:
        model = OllamaModel(ollama, os.getenv("RAG_OLLAMA_ORIGIN", "http://localhost:11434"))
    calibrated = json.loads(OUT.read_text())["threshold"] if OUT.is_file() else 0.55
    threshold = float(os.getenv("RAG_THRESHOLD") or calibrated)
    return Pipeline(QueryRewriter(model), DenseRetriever(), CrossEncoder(CACHE / "cross"),
                    WebSearch(os.getenv("TAVILY_API_KEY", "").strip(),
                              os.getenv("RAG_WEB_PROVIDER", "wikimedia")),
                    GroundedGenerator(model), threshold)


def table(items, reranked=False):
    rows = []
    for i, row in enumerate(items, 1):
        record = {"Rank": i, "Document": row.title, "Chunk ID": row.chunk_id,
                  "FAISS similarity": round(row.score, 4)}
        if reranked:
            record.update({"Stage 1 rank": row.stage1_rank, "Rank gain": (row.stage1_rank or i) - i,
                           "Logit": round(row.rerank_logit or 0, 4),
                           "Sigmoid score": round(row.rerank_score or 0, 4)})
        rows.append(record)
    return rows


def main() -> None:
    st.set_page_config(page_title="StageSignal RAG", layout="wide")
    st.title("StageSignal RAG")
    st.caption("Search fictional event-streaming runbooks and inspect the evidence behind each answer.")
    if "history" not in st.session_state:
        st.session_state.history = []
    example = st.radio("Example", ("Staging deployment", "Follow-up", "Web fallback", "Custom"), horizontal=True)
    seeds = {"Staging deployment": INTERNAL, "Follow-up": FOLLOWUP, "Web fallback": WEB, "Custom": ""}
    multi = st.toggle("Use conversational context", value=example == "Follow-up", key=f"context:{example}")
    if multi and example == "Follow-up":
        st.caption("Prior turn: Tell me about Kubernetes Worker Nodes.")
    with st.form("query_form"):
        query = st.text_input("Question", value=seeds[example], key=f"question:{example}", max_chars=700)
        st.caption("Queries may be sent to a public search provider when local evidence is weak. Use public demo text.")
        submitted = st.form_submit_button("Run pipeline", type="primary")
    if submitted:
        if not query.strip():
            st.warning("Enter a question.")
            return
        history = st.session_state.history if multi else []
        if multi and example == "Follow-up":
            history = ["Tell me about Kubernetes Worker Nodes."]
        try:
            with st.spinner("Retrieving, reranking, and checking evidence…"):
                result = create_pipeline().run(query, history)
        except (RuntimeError, OSError, ValueError) as exc:
            st.error(f"Pipeline could not run: {exc}")
            return
        st.session_state.history = [*st.session_state.history[-5:], query]
        st.session_state.last_result = result
    result = st.session_state.get("last_result")
    if result is None:
        return
    with st.sidebar:
        st.header("Pipeline state")
        if result.route_taken == "INTERNAL_RAG":
            st.success("INTERNAL_RAG")
        else:
            st.warning("WEB_FALLBACK")
        st.metric("Local confidence", f"{result.confidence_score:.3f}")
        st.progress(result.confidence_score)
        st.caption(f"Threshold: {result.threshold:.3f}")
        st.markdown("**Transformed query**")
        st.text(result.transformed_query)
        st.caption(result.rewrite_mode)
        if result.web_provider:
            st.caption(f"Web provider: {result.web_provider}")
        st.dataframe([{"Stage": stage, "ms": round(ms, 1)} for stage, ms in result.timings_ms.items()],
                     hide_index=True)
    for warning in result.warnings:
        st.warning(warning)
    st.header("Answer")
    st.caption(result.generation_mode)
    st.text(result.answer)
    for n, ref in enumerate(result.citations, 1):
        row = next((item for item in result.evidence if (item.url or item.chunk_id) == ref), None)
        if row:
            with st.popover(f"[{n}] Source"):
                st.text(row.title)
                st.text(row.content)
                if row.url:
                    st.link_button("Open web source", row.url)
                else:
                    st.code(ref, language=None)
    with st.expander(f"Stage 1 · {len(result.stage1)} FAISS candidates"):
        st.dataframe(table(result.stage1), hide_index=True)
    st.subheader("Stage 2 · Cross-encoder reranking")
    st.dataframe(table(result.stage2, reranked=True), hide_index=True)
    if result.web_provider:
        with st.expander(f"Web evidence · {len(result.evidence)} snippets", expanded=True):
            for row in result.evidence:
                st.text(row.title)
                st.text(row.content)
                if row.url:
                    st.link_button("Open result", row.url)
    if st.button("Clear conversation"):
        st.session_state.history = []
        st.session_state.pop("last_result", None)
        st.rerun()


if __name__ == "__main__":
    main()
