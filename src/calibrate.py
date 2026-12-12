"""Measure routing errors without calling live web search or a generation API."""
import json

from .reranker import CrossEncoder, confidence, needs_web
from .retriever import CACHE, ROOT, DenseRetriever
from .rewriter import QueryRewriter

OUT = ROOT / "data" / "gate_report.json"
GRID = (0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.90, 0.95, 0.98, 0.99)


def metrics(rows: list[dict], threshold: float) -> dict:
    internal = [row for row in rows if row["expected"] == "INTERNAL_RAG"]
    web = [row for row in rows if row["expected"] == "WEB_FALLBACK"]
    unnecessary = sum(needs_web(row["score"], threshold) for row in internal)
    missed = sum(not needs_web(row["score"], threshold) for row in web)
    return {
        "threshold": threshold,
        "false_fallbacks": unnecessary,
        "false_fallback_rate": unnecessary / len(internal),
        "missed_fallbacks": missed,
        "missed_fallback_rate": missed / len(web),
        "cases": len(rows),
        "correct": len(rows) - unnecessary - missed,
    }


def main() -> None:
    examples = json.loads((ROOT / "data" / "gate_examples.json").read_text())
    rewriter = QueryRewriter()
    retriever, reranker = DenseRetriever(), CrossEncoder(CACHE / "cross")
    rows = []
    for item in examples:
        query, _ = rewriter.rewrite(item["query"], item.get("history", []))
        reranked = reranker.rank(query, retriever.retrieve(query))
        rows.append({**item, "transformed": query, "score": confidence(reranked)})
    calibration = [row for row in rows if row["split"] == "calibration"]
    holdout = [row for row in rows if row["split"] == "holdout"]
    sweep = [metrics(calibration, t) for t in GRID]
    selected = min(sweep, key=lambda row: (
        row["false_fallbacks"] + 2 * row["missed_fallbacks"],
        abs(row["threshold"] - 0.55),
    ))
    report = {
        "threshold": selected["threshold"], "calibration": selected,
        "holdout": metrics(holdout, selected["threshold"]), "sweep": sweep, "examples": rows,
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("threshold", "calibration", "holdout")}, indent=2))


if __name__ == "__main__":
    main()
