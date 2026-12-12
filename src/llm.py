"""Bounded, tool-free OpenAI adapter shared by rewriting and synthesis."""
import json
from typing import Any, Protocol

import httpx


class ModelUnavailable(RuntimeError):
    pass


class TextModel(Protocol):
    model: str
    def complete(self, instruction: str, data: dict[str, Any], *, timeout: float) -> str: ...


class OpenAIModel:
    def __init__(self, key: str, model: str) -> None:
        self.key, self.model = key, f"OpenAI {model}"
        self.model_id = model

    def complete(self, instruction: str, data: dict[str, Any], *, timeout: float) -> str:
        try:
            response = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.key}"},
                json={
                    "model": self.model_id,
                    "messages": [
                        {"role": "system", "content": instruction},
                        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
                    ],
                    "response_format": {"type": "json_object"},
                    "max_completion_tokens": 700,
                },
                timeout=timeout,
            )
            response.raise_for_status()
            result = response.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise ModelUnavailable("The model request failed or timed out.") from exc
        if not isinstance(result, str):
            raise ModelUnavailable("The model did not return text.")
        return result


class OllamaModel:
    def __init__(self, model: str, origin: str) -> None:
        allowed = {"http://localhost:11434", "http://127.0.0.1:11434",
                   "http://host.docker.internal:11434"}
        if origin.rstrip("/") not in allowed:
            raise ValueError("Ollama origin must be the local host or Docker host bridge on port 11434.")
        self.model_id, self.origin = model, origin.rstrip("/")
        self.model = f"Ollama {model}"

    def complete(self, instruction: str, data: dict[str, Any], *, timeout: float) -> str:
        try:
            response = httpx.post(
                f"{self.origin}/api/chat", json={
                    "model": self.model_id, "stream": False, "format": "json",
                    "messages": [{"role": "system", "content": instruction},
                                 {"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
                    "options": {"temperature": 0, "num_predict": 500},
                }, timeout=timeout,
            )
            response.raise_for_status()
            result = response.json()["message"]["content"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ModelUnavailable("The local model request failed or timed out.") from exc
        if not isinstance(result, str):
            raise ModelUnavailable("The local model did not return text.")
        return result
