"""Brand book renderer (research R18, FR-046, FR-047): Markdown in brand book section order from
Jinja2 templates, with the rubric as a YAML block. Regulated numbers are never included."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

TEMPLATES = Path(__file__).with_name("templates")


@lru_cache
def _env() -> Environment:
    return Environment(  # noqa: S701 - Markdown output, not HTML
        loader=FileSystemLoader(str(TEMPLATES)),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=False,
    )


def render(
    profile: dict[str, Any], rubric: dict[str, Any], *, version: int, effective_date: str, lang: str
) -> str:
    colors = profile["palette"]["colors"]
    text = (
        _env()
        .get_template(f"brandbook.{lang}.md.j2")
        .render(
            p=profile,
            version=version,
            effective_date=effective_date,
            names={c["key"]: c["nameId"] for c in colors},
            names_en={c["key"]: c["nameEn"] for c in colors},
            rubric_yaml=yaml.safe_dump(rubric, allow_unicode=True, sort_keys=False, width=100),
        )
    )
    return text.replace("\u2014", ", ")
