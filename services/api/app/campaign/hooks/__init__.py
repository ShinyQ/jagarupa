"""Hook registry of the campaign engine (T012).

`register(name, impl)` installs a later feature's implementation (007, 008, 009, 010) and wins over
the default installed by the api wiring (`set_default`). The workflow resolves hooks with `get`
at call time, so a hook registered at startup applies to every new run.
"""

from __future__ import annotations

from typing import Any

from app.campaign.hooks.base import (
    BrandContext,
    BrandKnowledgeHook,
    ComposeResult,
    ComposerHook,
    ComposeRun,
    CopyRules,
    FinalGate,
    GuardianGate,
    RulesHook,
    RulesResolution,
    SaveApprovalHook,
    SaveResult,
    ScanResult,
)

HOOK_NAMES: tuple[str, ...] = (
    "brand_knowledge",
    "rules",
    "guardian",
    "composer",
    "final_gate",
    "save_approval",
)

_registered: dict[str, Any] = {}
_defaults: dict[str, Any] = {}


def _check(name: str) -> None:
    if name not in HOOK_NAMES:
        raise KeyError(f"Unknown campaign hook {name!r}; expected one of {HOOK_NAMES}")


def register(name: str, impl: Any) -> Any:
    """Install a feature implementation for `name` (overrides the default)."""
    _check(name)
    _registered[name] = impl
    return impl


def unregister(name: str) -> None:
    _check(name)
    _registered.pop(name, None)


def set_default(name: str, impl: Any) -> None:
    """Default implementation from the api wiring; used while no feature registered one."""
    _check(name)
    _defaults[name] = impl


def get(name: str) -> Any:
    _check(name)
    if name in _registered:
        return _registered[name]
    if name in _defaults:
        return _defaults[name]
    raise LookupError(f"Campaign hook {name!r} is not installed")


def is_registered(name: str) -> bool:
    """True when a feature (not the default) provides `name`."""
    _check(name)
    return name in _registered


def reset() -> None:
    """Drop feature registrations (tests)."""
    _registered.clear()


__all__ = [
    "HOOK_NAMES",
    "BrandContext",
    "BrandKnowledgeHook",
    "ComposeResult",
    "ComposeRun",
    "ComposerHook",
    "CopyRules",
    "FinalGate",
    "GuardianGate",
    "RulesHook",
    "RulesResolution",
    "SaveApprovalHook",
    "SaveResult",
    "ScanResult",
    "get",
    "is_registered",
    "register",
    "reset",
    "set_default",
    "unregister",
]
