"""Slop Detector definition as a pack (T038, research R13, FR-058).

`SlopDefinitionProvider.get() -> dict` returns the 007 `slop-detector.v1` body. The pack-backed
provider reads the latest `global/slop-detector` version (kind `slop_definition`, the body is
embedded at publish); when the pack store is unreachable it falls back to the file
`rules_packs/global/slop-detector.v1.yaml` (equal to the 007 file) and logs once. 007 consumes the
provider through `get_slop_provider()`; this module never imports the Guardian.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

import yaml

from app.rules.normalize import RULES_PACKS_DIR

if TYPE_CHECKING:
    from app.rules.store import PackStore

logger = logging.getLogger(__name__)

SLOP_PACK_ID = "global/slop-detector"
SLOP_FILE = RULES_PACKS_DIR / "global" / "slop-detector.v1.yaml"


class SlopDefinitionProvider(Protocol):
    def get(self) -> dict[str, Any]: ...


class FileSlopDefinitionProvider:
    def __init__(self, path: Path = SLOP_FILE) -> None:
        self.path = path

    def get(self) -> dict[str, Any]:
        return _load(str(self.path))


@lru_cache
def _load(path: str) -> dict[str, Any]:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


class PackSlopDefinitionProvider:
    def __init__(self, store: PackStore, fallback: SlopDefinitionProvider | None = None) -> None:
        self.store = store
        self.fallback = fallback or FileSlopDefinitionProvider()
        self._warned = False

    @property
    def version(self) -> int | None:
        latest = self.store.latest(SLOP_PACK_ID) if self.store.available else None
        return latest.version if latest is not None else None

    def get(self) -> dict[str, Any]:
        latest = self.store.latest(SLOP_PACK_ID) if self.store.available else None
        if latest is not None and latest.slop_definition:
            return dict(latest.slop_definition)
        if not self._warned:
            logger.warning("slop-detector pack unavailable; using the file definition")
            self._warned = True
        return self.fallback.get()


_provider: SlopDefinitionProvider | None = None


def set_slop_provider(provider: SlopDefinitionProvider | None) -> None:
    global _provider
    _provider = provider


def get_slop_provider() -> SlopDefinitionProvider:
    """The registered provider (api wiring) or the file provider."""
    return _provider or FileSlopDefinitionProvider()
