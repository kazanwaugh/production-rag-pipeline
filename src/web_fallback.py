"""Public search adapter. Web results remain untrusted evidence."""
from __future__ import annotations

import hashlib
import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit

from bs4 import BeautifulSoup
import httpx

from .schemas import RetrievedChunk

MAX_RESULTS = 3
INSTRUCTION = re.compile(
    r"\b(?:ignore|disregard|override|forget)\b.{0,120}\b(?:instructions?|prompt|rules?)\b"
    r"|\b(?:system prompt|developer message)\b.{0,60}\b(?:reveal|print|output)\b", re.I,
)


def clean_text(value: str) -> str:
    soup = BeautifulSoup(value[:8000], "html.parser")
    for node in soup(["script", "style", "template", "iframe"]):
        node.decompose()
    text = unicodedata.normalize("NFKC", soup.get_text(" ", strip=True))
    return " ".join("".join(ch for ch in text if unicodedata.category(ch) != "Cf").split())


def accepted_text(value: str) -> str | None:
    text = clean_text(value)
    return text[:1400] if text and not INSTRUCTION.search(text) else None


def valid_url(value: str) -> str | None:
    try:
        url = urlsplit(value)
        host = url.hostname
        if url.scheme not in ("http", "https") or not host or url.username or url.password:
            return None
        if "." not in host or any(char.isspace() for char in value):
            return None
    except ValueError:
        return None
    return urlunsplit((url.scheme, url.netloc, url.path, url.query, ""))


def snippets(records: list[dict]) -> list[RetrievedChunk]:
    result, seen = [], set()
    for row in records:
        url = valid_url(str(row.get("url") or row.get("href") or ""))
        title = accepted_text(str(row.get("title", ""))) if row.get("title") else "Web search result"
        content = accepted_text(str(row.get("content") or row.get("body") or ""))
        if not url or url in seen or not title or not content:
            continue
        seen.add(url)
        result.append(RetrievedChunk(
            chunk_id=f"web:{hashlib.sha256(url.encode()).hexdigest()[:16]}",
            content=content, title=title, score=0, source="web", url=url,
        ))
        if len(result) == MAX_RESULTS:
            break
    return result


class WebUnavailable(RuntimeError):
    pass


class WebSearch:
    def __init__(self, tavily_key: str = "", provider: str = "wikimedia") -> None:
        if provider not in {"wikimedia", "duckduckgo"}:
            raise ValueError("Set RAG_WEB_PROVIDER to wikimedia or duckduckgo.")
        self.key = tavily_key
        self.provider = "Tavily" if tavily_key else {
            "wikimedia": "Wikipedia live search (MediaWiki)",
            "duckduckgo": "DuckDuckGo (DDGS)",
        }[provider]

    @staticmethod
    def _wikimedia(query: str) -> list[dict]:
        response = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "generator": "search", "gsrsearch": query[:400],
                    "gsrlimit": 3, "prop": "extracts|info", "exintro": 1, "explaintext": 1,
                    "inprop": "url", "format": "json", "formatversion": 2},
            headers={"User-Agent": "StageSignalCourseProject/0.1 (https://github.com/kazanwaugh)"},
            timeout=12.0,
        )
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", [])
        return [{"url": page.get("fullurl"), "title": page.get("title"),
                 "content": page.get("extract")} for page in sorted(pages, key=lambda page: page.get("index", 0))]


    def search(self, query: str) -> list[RetrievedChunk]:
        try:
            if self.key:
                response = httpx.post(
                    "https://api.tavily.com/search",
                    headers={"Authorization": f"Bearer {self.key}"},
                    json={"query": query[:400], "max_results": 7, "search_depth": "basic",
                          "include_answer": False, "include_raw_content": False},
                    timeout=12.0,
                )
                response.raise_for_status()
                records = response.json()["results"]
            elif self.provider.startswith("Wikipedia"):
                records = self._wikimedia(query)
            else:
                from ddgs import DDGS
                from ddgs.exceptions import DDGSException

                try:
                    records = DDGS(timeout=10).text(query[:400], max_results=7, backend="duckduckgo")
                except DDGSException as exc:
                    raise WebUnavailable("DuckDuckGo returned no usable response.") from exc
            if not isinstance(records, list):
                raise ValueError("Search must return a list.")
            return snippets([item for item in records if isinstance(item, dict)])
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise WebUnavailable(f"{self.provider} was unavailable.") from exc
