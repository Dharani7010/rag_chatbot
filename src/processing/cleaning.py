"""Text cleaning / normalization pipeline applied before chunking."""
from __future__ import annotations

import re
import unicodedata

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_MULTI_WS_RE = re.compile(r"[ \t]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class TextCleaner:
    def __init__(
        self,
        lowercase: bool = False,
        strip_html: bool = True,
        normalize_whitespace: bool = True,
    ):
        self.lowercase = lowercase
        self.strip_html = strip_html
        self.normalize_whitespace = normalize_whitespace

    def clean(self, text: str) -> str:
        if not text:
            return ""

        text = unicodedata.normalize("NFKC", text)
        text = _CONTROL_CHARS_RE.sub("", text)

        if self.strip_html:
            text = _HTML_TAG_RE.sub(" ", text)

        if self.normalize_whitespace:
            text = _MULTI_WS_RE.sub(" ", text)
            text = _MULTI_NEWLINE_RE.sub("\n\n", text)
            text = "\n".join(line.strip() for line in text.split("\n"))

        if self.lowercase:
            text = text.lower()

        return text.strip()
