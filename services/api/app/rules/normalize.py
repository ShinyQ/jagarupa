"""Text normalization with offset maps for lexicon matching (research R4, T016).

Profiles:
- `none`: text as is;
- `basic`: NFKC, casefold, zero-width characters removed, whitespace runs collapsed to one space;
- `slang_id`: `basic` plus repeated letters collapsed (`repeatedLetters`), digit-for-letter
  substitution inside letter-led alphanumeric tokens (gr4tis, s3hat; prices and sizes stay) and
  the Indonesian abbreviation table (bkn > bukan), all from `rules_packs/_normalization.yaml`.

`normalize(text, profile)` returns the normalized string and, for every normalized character, the
`(start, end)` span of the original text it came from, so evidence quotes are exact spans of the
user's text.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

RULES_PACKS_DIR = Path(__file__).resolve().parents[2] / "rules_packs"
NORMALIZATION_FILE = RULES_PACKS_DIR / "_normalization.yaml"
ZERO_WIDTH = frozenset("\u200b\u200c\u200d\u2060\ufeff\u00ad")
DEFAULT_DIGITS = {"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t"}
DEFAULT_ABBREVIATIONS = {"bkn": "bukan", "bgt": "banget", "yg": "yang", "bkin": "bikin"}
_TOKEN = re.compile(r"\w+", re.UNICODE)


@dataclass(frozen=True)
class SlangTable:
    digits: dict[str, str]
    abbreviations: dict[str, str]
    repeat_min: int = 3
    repeat_to: int = 2
    digit_starts_with_letter: bool = True
    digit_min_letters: int = 2
    digit_max_digits: int = 2


def _pick(data: dict[str, Any], *names: str) -> Any:
    for name in names:
        if isinstance(data, dict) and data.get(name) is not None:
            return data[name]
    return None


@lru_cache
def slang_table(path: str = str(NORMALIZATION_FILE)) -> SlangTable:
    """`profiles.slang_id` of `_normalization.yaml` (repeatedLetters, digitForLetter,
    abbreviations); built-in defaults when the file is absent."""
    file = Path(path)
    data: dict[str, Any] = {}
    if file.exists():
        data = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
    node = (data.get("profiles") or {}).get("slang_id") or data
    repeated = _pick(node, "repeatedLetters") or {}
    digit = _pick(node, "digitForLetter") or {}
    digits = _pick(digit, "map") or DEFAULT_DIGITS
    abbreviations = _pick(node, "abbreviations") or DEFAULT_ABBREVIATIONS
    return SlangTable(
        digits={str(k): str(v) for k, v in dict(digits).items()},
        abbreviations={str(k).lower(): str(v).lower() for k, v in dict(abbreviations).items()},
        repeat_min=max(2, int(repeated.get("minRun", 3))),
        repeat_to=max(1, int(repeated.get("collapseTo", 2))),
        digit_starts_with_letter=bool(digit.get("tokenStartsWithLetter", True)),
        digit_min_letters=int(digit.get("minLetters", 2)),
        digit_max_digits=int(digit.get("maxDigits", 2)),
    )


@dataclass(frozen=True)
class Normalized:
    text: str
    spans: tuple[tuple[int, int], ...]

    def original_span(self, start: int, end: int) -> tuple[int, int]:
        if not self.spans or start >= end:
            return (0, 0)
        return (self.spans[start][0], self.spans[end - 1][1])


def _basic(text: str) -> tuple[list[str], list[tuple[int, int]]]:
    chars: list[str] = []
    spans: list[tuple[int, int]] = []
    last_space = True
    for i, ch in enumerate(text):
        if ch in ZERO_WIDTH:
            continue
        folded = unicodedata.normalize("NFKC", ch).casefold()
        for out in folded:
            if out.isspace():
                if last_space:
                    continue
                chars.append(" ")
                spans.append((i, i + 1))
                last_space = True
                continue
            chars.append(out)
            spans.append((i, i + 1))
            last_space = False
    while chars and chars[-1] == " ":
        chars.pop()
        spans.pop()
    return chars, spans


def _slang(
    chars: list[str], spans: list[tuple[int, int]], table: SlangTable
) -> tuple[list[str], list[tuple[int, int]]]:
    text = "".join(chars)
    out_chars: list[str] = []
    out_spans: list[tuple[int, int]] = []
    pos = 0
    for match in _TOKEN.finditer(text):
        for j in range(pos, match.start()):
            out_chars.append(text[j])
            out_spans.append(spans[j])
        pos = match.end()
        token = match.group()
        idx = list(range(match.start(), match.end()))
        letters = sum(1 for c in token if c.isalpha())
        digits = sum(1 for c in token if c.isdigit())
        if (
            digits
            and letters >= table.digit_min_letters
            and digits <= table.digit_max_digits
            and (token[0].isalpha() or not table.digit_starts_with_letter)
        ):
            token = "".join(table.digits.get(c, c) for c in token)
        # Collapse runs of `repeat_min` or more equal letters to `repeat_to` letters.
        collapsed: list[str] = []
        cidx: list[int] = []
        k = 0
        while k < len(token):
            run = k
            while run < len(token) and token[run] == token[k]:
                run += 1
            if token[k].isalpha() and run - k >= table.repeat_min:
                collapsed.extend(token[k : k + table.repeat_to])
                cidx.extend(idx[k : k + table.repeat_to])
            else:
                collapsed.extend(token[k:run])
                cidx.extend(idx[k:run])
            k = run
        word = "".join(collapsed)
        expansion = table.abbreviations.get(word)
        if expansion is not None:
            span = (spans[idx[0]][0], spans[idx[-1]][1])
            out_chars.extend(expansion)
            out_spans.extend([span] * len(expansion))
        else:
            out_chars.extend(collapsed)
            out_spans.extend(spans[c] for c in cidx)
    for j in range(pos, len(text)):
        out_chars.append(text[j])
        out_spans.append(spans[j])
    return out_chars, out_spans


def normalize(text: str, profile: str = "basic", table: SlangTable | None = None) -> Normalized:
    if profile == "none":
        return Normalized(text, tuple((i, i + 1) for i in range(len(text))))
    chars, spans = _basic(text)
    if profile == "slang_id":
        chars, spans = _slang(chars, spans, table or slang_table())
    return Normalized("".join(chars), tuple(spans))


def normalize_term(term: str, profile: str = "basic") -> str:
    return normalize(term, profile).text


def tokens(norm: Normalized) -> list[tuple[str, int, int]]:
    """Word tokens of a normalized text with normalized offsets."""
    return [(m.group(), m.start(), m.end()) for m in _TOKEN.finditer(norm.text)]
