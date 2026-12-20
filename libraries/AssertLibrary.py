"""AssertLibrary — pass/fail keywords for model outputs."""

from __future__ import annotations

import re

from robot.api.deco import keyword, library


def _levenshtein(a: list[str], b: list[str]) -> int:
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


@library(scope="GLOBAL", auto_keywords=False)
class AssertLibrary:
    """Assertions used by all suites."""

    @keyword("Match")
    def match(self, text: str, pattern: str, msg: str | None = None):
        """Regex match (case-insensitive). Fails if not found."""
        if not re.search(pattern, text, re.IGNORECASE):
            raise AssertionError(msg or f"{text!r} does not match /{pattern}/")

    @keyword("WER Below")
    def wer_below(self, actual: str, expected: str, limit: float = 0.1):
        """Word error rate of actual vs expected must be below limit (0..1)."""
        ref = expected.lower().split()
        hyp = actual.lower().split()
        wer = _levenshtein(ref, hyp) / max(len(ref), 1)
        if wer > limit:
            raise AssertionError(f"WER {wer:.3f} exceeds {limit}: {actual!r}")

    @keyword("Latency Below")
    def latency_below(self, measured, limit):
        """measured and limit may be numbers (seconds) or strings like '1.5s' / '800ms'."""
        m = self._seconds(measured)
        lim = self._seconds(limit)
        if m > lim:
            raise AssertionError(f"latency {m:.3f}s exceeds {lim:.3f}s")

    @keyword("Pass")
    def pass_(self):
        """Explicit pass point."""
        return None

    @staticmethod
    def _seconds(value) -> float:
        if isinstance(value, int | float):
            return float(value)
        s = str(value).strip().lower()
        if s.endswith("ms"):
            return float(s[:-2]) / 1000.0
        if s.endswith("s"):
            return float(s[:-1])
        return float(s)
