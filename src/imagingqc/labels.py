"""Report-language labels for technical limitations.

A positive report names exposure, motion, rotation, inspiratory effort, or a
limited examination in the findings or the impression. A negation in the 40
characters before the match removes that hit. The word "artifact" is not used:
in this collection it usually means overlapping anatomy, not acquisition.
"""

from __future__ import annotations

import re

NEGATION = re.compile(
    r"\b(no|not|without|absence of|negative for|free of)\b",
    re.IGNORECASE,
)
PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "exposure",
        re.compile(
            r"under[\s-]?expos|over[\s-]?expos|under[\s-]?penetrat|over[\s-]?penetrat",
            re.IGNORECASE,
        ),
    ),
    (
        "motion",
        re.compile(
            r"motion artifact|motion artefact|patient motion|degraded by motion|"
            r"breathing artifact|respiratory motion",
            re.IGNORECASE,
        ),
    ),
    ("rotation", re.compile(r"\brotat\w*", re.IGNORECASE)),
    (
        "inspiration",
        re.compile(
            r"poor inspirat|limited inspirat|underexpand|hypoinflat|low lung volumes",
            re.IGNORECASE,
        ),
    ),
    (
        "limited_exam",
        re.compile(
            r"technically limited|technically suboptimal|suboptimal technique|"
            r"limited exam|limited study",
            re.IGNORECASE,
        ),
    ),
)


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[\.;])\s+|\n", text)
    return [part.strip() for part in parts if part.strip()]


def categories_in_text(text: str) -> set[str]:
    found: set[str] = set()
    for sentence in _sentences(text or ""):
        for name, pattern in PATTERNS:
            match = pattern.search(sentence)
            if match is None:
                continue
            window = sentence[max(0, match.start() - 40) : match.start()]
            if NEGATION.search(window):
                continue
            found.add(name)
    return found


def is_technical(text: str) -> bool:
    return bool(categories_in_text(text))
