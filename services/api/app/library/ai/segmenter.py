"""rembg segmenter (research R9, constitution IV): CPU, one session per process, one worker.

Weights are baked into the image at build (`scripts/fetch_segmenter_models.py`, `U2NET_HOME`);
the session is created lazily on first use and reused. Inference runs on a single-thread
executor at `cutout.inferenceLongEdge` px and the mask is upscaled to the input size.
"""

from __future__ import annotations

import asyncio
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from PIL import Image


class RembgSegmenter:
    def __init__(
        self, model: str, *, workers: int = 1, inference_long_edge: int = 1024, home: str = ""
    ) -> None:
        self.model = model
        self.name = f"rembg:{model}"
        self._long_edge = inference_long_edge
        self._home = home
        self._executor = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="segmenter")
        self._session: Any = None
        self._lock = threading.Lock()

    def _get_session(self) -> Any:
        with self._lock:
            if self._session is None:
                if self._home:
                    os.environ.setdefault("U2NET_HOME", self._home)
                from rembg import new_session

                self._session = new_session(self.model)
            return self._session

    def _infer(self, image: Image.Image) -> Image.Image:
        from rembg import remove

        session = self._get_session()
        rgb = image.convert("RGB")
        small = rgb.copy()
        small.thumbnail((self._long_edge, self._long_edge), Image.Resampling.LANCZOS)
        mask = remove(small, only_mask=True, session=session)
        if not isinstance(mask, Image.Image):
            raise RuntimeError("segmenter returned no mask")
        mask = mask.convert("L")
        if mask.size != image.size:
            mask = mask.resize(image.size, Image.Resampling.BILINEAR)
        return mask

    async def mask(self, image: Image.Image) -> Image.Image:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, self._infer, image)

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)


_SEGMENTERS: dict[str, RembgSegmenter] = {}
_SEGMENTERS_LOCK = threading.Lock()


def get_segmenter(
    model: str, *, workers: int = 1, inference_long_edge: int = 1024, home: str = ""
) -> RembgSegmenter:
    """Process-wide segmenter per model (the session is loaded once)."""
    with _SEGMENTERS_LOCK:
        seg = _SEGMENTERS.get(model)
        if seg is None:
            seg = RembgSegmenter(
                model, workers=workers, inference_long_edge=inference_long_edge, home=home
            )
            _SEGMENTERS[model] = seg
        return seg
