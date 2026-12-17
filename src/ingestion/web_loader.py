"""Load documents by fetching web pages or JSON API endpoints."""
from __future__ import annotations

from typing import Iterable, List

from src.ingestion.base import RawDocument


class WebLoader:
    def __init__(self, timeout_seconds: int = 15, user_agent: str = "rag-system/1.0"):
        self.timeout_seconds = timeout_seconds
        self.user_agent = user_agent

    def load(self, urls: List[str], **kwargs) -> Iterable[RawDocument]:
        try:
            import requests
        except ImportError as e:
            raise ImportError("requests is required for web ingestion. Install with `pip install requests`.") from e

        headers = {"User-Agent": self.user_agent}
        for url in urls:
            try:
                resp = requests.get(url, headers=headers, timeout=self.timeout_seconds)
                resp.raise_for_status()
            except Exception as e:  # noqa: BLE001
                # Skip unreachable URLs but don't kill the whole ingestion run.
                yield RawDocument(text="", metadata={"source_type": "web", "url": url, "error": str(e)})
                continue

            content_type = resp.headers.get("Content-Type", "")
            if "application/json" in content_type:
                text = resp.text
            else:
                text = self._extract_text_from_html(resp.text)

            if not text.strip():
                continue
            metadata = {"source_type": "web", "url": url, "status_code": resp.status_code}
            yield RawDocument(text=text, metadata=metadata)

    @staticmethod
    def _extract_text_from_html(html: str) -> str:
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            # Fall back to raw HTML if bs4 isn't installed — the cleaning
            # pipeline will strip tags downstream if strip_html is enabled.
            return html
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        return soup.get_text(separator="\n").strip()
