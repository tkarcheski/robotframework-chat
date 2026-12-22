"""redact — regex-based secret scrubbing for logs and recorded evidence.

Secret-like strings (API keys, tokens, passwords, credentialed URLs) are
replaced with [REDACTED] before anything reaches JSONL or Robot log output.
"""

from __future__ import annotations

import re

from robot.api.deco import keyword

REDACTED = "[REDACTED]"

_PATTERNS = (
    (re.compile(r"sk-[A-Za-z0-9_-]{8,}"), REDACTED),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}"), REDACTED),
    (re.compile(r"github_pat_[A-Za-z0-9_]{16,}"), REDACTED),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{16,}"), rf"\1{REDACTED}"),
    (
        re.compile(
            r"(?i)\b(api[_-]?key|access[_-]?token|auth[_-]?token|token|secret|password|passwd|pwd)"
            r"\b([\"']?\s*[:=]\s*)(\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|[^\s\"',;}]+)"
        ),
        rf"\1\2{REDACTED}",
    ),
    (re.compile(r"(?i)([a-z][a-z0-9+.-]*://)[^/\s:@]+:[^/\s@]+@"), rf"\1{REDACTED}@"),
)


@keyword("Redact Text")
def redact_text(text: str) -> str:
    """Replace every secret-like substring in text with [REDACTED]."""
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


@keyword("Redact Record")
def redact_obj(obj):
    """Recursively redact every string inside dicts, lists, and tuples."""
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, dict):
        return {k: redact_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_obj(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(redact_obj(v) for v in obj)
    return obj
