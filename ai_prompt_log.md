# Baseline and verification log

The [initial prompt](audit/initial_prompt.txt) asked for a compact first-pass routing and prompt assembly sketch. The [raw sketch](audit/baseline_draft.py.txt) is preserved separately and never imported by the application.

## 1. Ranking scores need the right scale

The draft compared a raw cross-encoder logit against a threshold intended for a score between zero and one. A raw logit of 0.40 incorrectly took the web route. Its sigmoid is about 0.60 and should clear a 0.55 cutoff.

```diff
- confidence = ranked[0][0]
+ score = sigmoid(logit)
+ confidence = max(candidate.rerank_score for candidate in reranked)
```

The final confidence function uses zero for an empty list. The routing check explicitly sends an empty candidate list to fallback. See `src/reranker.py` and `tests/test_reranker.py`.

## 2. Web evidence needs a boundary and citation verification

The sketch appended untrusted snippets to instructions and accepted whatever text came back. The final path validates HTTP(S) URLs, removes invisible HTML, quarantines instruction-like snippets, and sends accepted text as source records. The model receives no tools. The renderer checks that every selected span occurs in the indexed source and resolves its citation from trusted metadata.

```diff
- generate(instructions + "\n".join(evidence) + question)
+ sources = safe_sources(evidence)
+ completion = model.complete(fixed_instruction, structured_sources)
+ accept_only_quotes_found_in_the_cited_source(completion, sources)
```

The last line summarizes the validation in `src/generator.py`. The test suite supplies a hostile snippet and a completion with an unsupported quote. These controls reduce risk and do not make web results trustworthy.

## 3. Rewrite failures and exact flags

The draft assumed a timely rewrite and had no input check. The final rewriter rejects empty input and keeps exact identifiers. A provider timeout or invalid output uses the deterministic contextual rewrite. Tests cover the `--simulate` flag and the worker-node pronoun example.

## 4. Repeat launches and corpus changes

The baseline interface left index persistence unspecified. The final retriever keys its FAISS file on the corpus, model revision, and chunking version. It loads a matching index rather than re-embedding or appending duplicate vectors on a normal restart. Index writes are atomic so concurrent first loads do not expose a partial file.

## Verification

Run `uv run --locked pytest -v` and `uv run --locked python -m src.calibrate`. The app also exposes the query rewrite, both ranking stages, and internal or web citation evidence for manual inspection.
