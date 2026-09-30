"""Process-wide concurrency bounds for library model calls (research R3, FR-011).

One semaphore per event loop (the api runs a single loop; tests create one per test), sized by
`concurrency.modelCalls` in `config/library.yaml`.
"""

from __future__ import annotations

import asyncio
import weakref

_DEFAULT_MODEL_CALLS = 6
_limit = _DEFAULT_MODEL_CALLS
_semaphores: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = (
    weakref.WeakKeyDictionary()
)


def configure_model_calls(limit: int) -> None:
    """Set the bound; applies to semaphores created afterwards (call once at startup)."""
    global _limit
    _limit = max(1, int(limit))


def model_slot() -> asyncio.Semaphore:
    """Semaphore bounding concurrent model and service calls in this process."""
    loop = asyncio.get_running_loop()
    sem = _semaphores.get(loop)
    if sem is None:
        sem = asyncio.Semaphore(_limit)
        _semaphores[loop] = sem
    return sem
