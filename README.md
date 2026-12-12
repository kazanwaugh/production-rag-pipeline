# StageSignal production RAG pipeline

StageSignal is a fictional assistant for cloud infrastructure used to stream live events. Its knowledge base contains five original technical documents covering networking, deployment, encoding workers, observability, and access policy. The app exposes the retrieved passages, rank changes, gate decision, cited answer, and per-stage timings.

## Architecture

```mermaid
flowchart TD
    U["Question and optional prior turn"] --> Q["Rewrite with context"]
    Q --> D["MiniLM bi-encoder and FAISS (K1 = 20)"]
    D --> R["MiniLM cross-encoder (K2 = 5)"]
    R --> G{"Top sigmoid score meets cutoff?"}
    G -->|Yes| I["Keep strong internal passages"]
    G -->|No| W["Live web search"]
    W --> S["Validate URLs and quarantine suspect text"]
    I --> A["Select evidence and verify quotes"]
    S --> A
    A --> O["Cited answer or abstention"]
```

Week 5 SearchWorkbench contributed its pinned MiniLM ONNX embedding runner, normalized FAISS HNSW index, and heading-aware chunker. The new course project uses its own source corpus, calibration questions, reranker, routing, and dashboard. A content fingerprint includes corpus paths and content, embedding revision, and chunking version. FAISS is atomically cached by fingerprint and loaded on repeat launches.

## Start locally

Install [uv](https://docs.astral.sh/uv/). In the project folder, run:

```sh
uv sync --locked
uv run --locked python -m streamlit run src/app.py
```

Open http://localhost:8501. The first query can take longer while the two pinned model files download (about 175 MiB total) and the index builds. Internet access is needed for the initial weights and live web search. Repeated launches reuse verified model files and the FAISS index.

### Local container demo

```sh
docker compose up --build
```

The Compose service binds to localhost at port 8501 and preserves the model and index cache in a named volume. If the Week 5 app is still using port 8501, stop that app or change the left-hand port in Compose. To run the unit tests in the container:

```sh
docker compose exec stagesignal /app/.venv/bin/pytest -v
```

Docker configuration is supplied. The end-to-end checks recorded here ran in the local Python environment.

### Configuration

The app runs without keys. For optional services, copy `.env.example` to `.env` and fill in the relevant fields. Restart the app to apply changes. Keep `.env` out of GitHub and off-screen.

- **Embedding model:** `sentence-transformers/all-MiniLM-L6-v2` via local ONNX.
- **Cross-encoder:** `cross-encoder/ms-marco-MiniLM-L6-v2` via local ONNX. It scores query–passage pairs jointly.
- **Default generation:** local extractive answers with verified citations. The UI labels this mode.
- **Optional generation and rewriting:** Set `OPENAI_API_KEY` and keep the default `OPENAI_MODEL=gpt-4o-mini` if your API account has access. For a no-key local LLM, run Ollama, pull `qwen2.5:1.5b`, and set `RAG_OLLAMA_MODEL=qwen2.5:1.5b`. For Docker on a Mac with Ollama on the host, set `RAG_OLLAMA_ORIGIN=http://host.docker.internal:11434`. If both providers are set, OpenAI wins. Failed requests fall back to local processing.
- **Default web tool:** Wikipedia live search via the MediaWiki API. This is public live web evidence limited to the encyclopedia.
- **Optional wider web tools:** Set `TAVILY_API_KEY` for Tavily, or set `RAG_WEB_PROVIDER=duckduckgo` for keyless DuckDuckGo through DDGS. DDGS returned no results in the verification environment, so the packaged default uses the verified Wikimedia path.
- **Gate override:** `RAG_THRESHOLD` may override the value selected in the calibration report.

## Calibration and QA

```sh
uv run --locked pytest -v
uv run --locked python -m src.calibrate
```

The gate uses the strongest sigmoid score among reranked local candidates. The score is a normalized ranking signal, not a probability that the answer is correct. At equality the query stays local. Empty candidates always trigger fallback. Lower-scoring local passages are omitted from the evidence passed to the generator.

I swept ten cutoffs over 12 labeled calibration questions. I counted unnecessary fallbacks for questions the handbook answers, and missed fallbacks when an unsupported question stays local. I weighted a missed fallback twice as heavily and broke ties toward 0.55. Several values tied on this small dataset, so the selected cutoff is **0.55**. At that cutoff the measured calibration set had **0 unnecessary** and **0 missed** fallbacks, and the separate six-question holdout had **0 unnecessary** and **0 missed** fallbacks. The [report](data/gate_report.json) includes the individual scores and the full sweep. This is a small demo with a local rewriter, so the same rates are unlikely on a different corpus or with an LLM rewrite.

The automated suite checks follow-up resolution, exact flags, timeout fallback, sigmoid scaling, gate boundaries, routing, URL checks, unsafe snippet rejection, and citation verification. Provider-independent tests use fixtures. Separately, live verification ran both MiniLM models through the staging and follow-up queries, and obtained a cited Neptune answer through live Wikimedia search.

## Code audit

See [ai_prompt_log.md](ai_prompt_log.md) for the baseline sketch, four review findings, and code corrections. After the gate selects evidence, the generator gets a fixed instruction and a structured source payload. The answer renderer only accepts exact, attributable spans from accepted sources. Snippet filtering is one layer of defense. It cannot prove that a benign-looking source is trustworthy or that a verified quote answers every aspect of a question. The UI shows the source evidence so the user can inspect it.

## Demo sequence

1. **Staging deployment:** open the two ranking tables and the internal citation.
2. **Follow-up:** show how “its” gets the Kubernetes Worker Nodes context.
3. **Web fallback:** use the Neptune preset and open the external URL.
4. **QA:** run the test suite while recording.

References: [FAISS indexes](https://github.com/facebookresearch/faiss/wiki/Faiss-indexes), [Sentence Transformers cross-encoder usage](https://www.sbert.net/docs/cross_encoder/usage/usage.html), [MediaWiki search](https://www.mediawiki.org/wiki/API:Search_and_discovery), [Tavily search](https://docs.tavily.com/documentation/api-reference/endpoint/search), [Ollama chat API](https://docs.ollama.com/api/chat).
