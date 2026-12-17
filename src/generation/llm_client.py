"""LLM client abstraction. Swap providers purely via config — the rest of
the system only calls `.complete(prompt, system, history)`.
"""
from __future__ import annotations

import logging
from typing import List, Optional, Protocol, Tuple

logger = logging.getLogger("rag_llm")


class LLMClient(Protocol):
    def complete(self, prompt: str, system: str = "", history: Optional[List[Tuple[str, str]]] = None) -> str:
        ...


class AnthropicClient:
    def __init__(self, model: str, api_key: str, max_tokens: int = 1024, temperature: float = 0.2):
        try:
            import anthropic
        except ImportError as e:
            raise ImportError("anthropic is required. Install with `pip install anthropic`.") from e
        if not api_key:
            raise ValueError("Anthropic API key not set. Set the ANTHROPIC_API_KEY environment variable.")
        self._client = anthropic.Anthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature

    def complete(self, prompt: str, system: str = "", history: Optional[List[Tuple[str, str]]] = None) -> str:
        messages = self._build_messages(prompt, history)
        response = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            system=system or None,
            messages=messages,
        )
        return "".join(block.text for block in response.content if getattr(block, "type", None) == "text").strip()

    @staticmethod
    def _build_messages(prompt: str, history: Optional[List[Tuple[str, str]]]):
        messages = []
        for user_turn, assistant_turn in history or []:
            messages.append({"role": "user", "content": user_turn})
            messages.append({"role": "assistant", "content": assistant_turn})
        messages.append({"role": "user", "content": prompt})
        return messages


class OpenAIClient:
    def __init__(self, model: str, api_key: str, max_tokens: int = 1024, temperature: float = 0.2):
        try:
            from openai import OpenAI
        except ImportError as e:
            raise ImportError("openai is required. Install with `pip install openai`.") from e
        if not api_key:
            raise ValueError("OpenAI API key not set. Set the OPENAI_API_KEY environment variable.")
        self._client = OpenAI(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature

    def complete(self, prompt: str, system: str = "", history: Optional[List[Tuple[str, str]]] = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        for user_turn, assistant_turn in history or []:
            messages.append({"role": "user", "content": user_turn})
            messages.append({"role": "assistant", "content": assistant_turn})
        messages.append({"role": "user", "content": prompt})

        response = self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
        )
        return (response.choices[0].message.content or "").strip()


class GeminiClient:
    """Generation via the Google Gemini REST API."""

    def __init__(self, model: str, api_key: str, max_tokens: int = 1024, temperature: float = 0.2):
        try:
            import requests
        except ImportError as e:
            raise ImportError("requests is required. Install with `pip install requests`.") from e
        if not api_key:
            raise ValueError("Gemini API key not set. Set the GEMINI_API_KEY environment variable.")
        self._requests = requests
        self.model = model
        self.api_key = api_key
        self.max_tokens = max_tokens
        self.temperature = temperature

    def complete(self, prompt: str, system: str = "", history: Optional[List[Tuple[str, str]]] = None) -> str:
        contents = []
        for user_turn, assistant_turn in history or []:
            contents.append({"role": "user", "parts": [{"text": user_turn}]})
            contents.append({"role": "model", "parts": [{"text": assistant_turn}]})
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        payload = {
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": self.max_tokens,
                "temperature": self.temperature,
            },
        }
        if system:
            payload["system_instruction"] = {"parts": [{"text": system}]}

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        logger.info("Gemini request: model=%s", self.model)
        try:
            resp = self._requests.post(url, params={"key": self.api_key}, json=payload, timeout=120)
        except self._requests.RequestException as e:
            raise RuntimeError(f"Could not reach Gemini API: {e}") from e

        if resp.status_code != 200:
            raise RuntimeError(f"Gemini API error ({resp.status_code}): {resp.text[:500]}")

        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise RuntimeError(f"Gemini returned no candidates: {str(data)[:500]}")
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(part.get("text", "") for part in parts).strip()


class OllamaClient:
    """Fully local generation via a running Ollama server — no API key, no data leaving the machine."""

    def __init__(self, model: str, base_url: str = "http://localhost:11434", max_tokens: int = 1024, temperature: float = 0.2):
        try:
            import requests
        except ImportError as e:
            raise ImportError("requests is required. Install with `pip install requests`.") from e
        self._requests = requests
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.max_tokens = max_tokens
        self.temperature = temperature

    def complete(self, prompt: str, system: str = "", history: Optional[List[Tuple[str, str]]] = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        for user_turn, assistant_turn in history or []:
            messages.append({"role": "user", "content": user_turn})
            messages.append({"role": "assistant", "content": assistant_turn})
        messages.append({"role": "user", "content": prompt})

        resp = self._requests.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.model,
                "messages": messages,
                "stream": False,
                "options": {"temperature": self.temperature, "num_predict": self.max_tokens},
            },
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json().get("message", {}).get("content", "").strip()


def build_llm_client(config) -> LLMClient:
    provider = config.get("generation.provider", "anthropic")

    if provider == "gemini":
        return GeminiClient(
            model=config.get("generation.gemini.model", "gemini-3.5-flash-lite"),
            api_key=config.resolve_secret("generation.gemini.api_key_env"),
            max_tokens=config.get("generation.gemini.max_tokens", 1024),
            temperature=config.get("generation.gemini.temperature", 0.2),
        )
    elif provider == "anthropic":
        return AnthropicClient(
            model=config.get("generation.anthropic.model", "claude-sonnet-4-6"),
            api_key=config.resolve_secret("generation.anthropic.api_key_env"),
            max_tokens=config.get("generation.anthropic.max_tokens", 1024),
            temperature=config.get("generation.anthropic.temperature", 0.2),
        )
    elif provider == "openai":
        return OpenAIClient(
            model=config.get("generation.openai.model", "gpt-4o-mini"),
            api_key=config.resolve_secret("generation.openai.api_key_env"),
            max_tokens=config.get("generation.openai.max_tokens", 1024),
            temperature=config.get("generation.openai.temperature", 0.2),
        )
    elif provider == "ollama":
        return OllamaClient(
            model=config.get("generation.ollama.model", "llama3.1"),
            base_url=config.get("generation.ollama.base_url", "http://localhost:11434"),
            max_tokens=config.get("generation.ollama.max_tokens", 1024),
            temperature=config.get("generation.ollama.temperature", 0.2),
        )
    else:
        raise ValueError(f"Unknown generation provider '{provider}'")
