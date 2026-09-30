"""Embed (T032, research R7): Vision image vector on the working JPEG and `embed` text vector
over name, variant, captions, tags and category label. Vectors stay in memory for dedupe,
clustering and the index push. An image vector failure sets `embeddings.image = pending`
(the reconciler retries) and ingest continues (FR-018)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from app.library.models import Models
from app.library.pipeline.state import AssetWork
from app.library.search.documents import embedding_text

if TYPE_CHECKING:
    from app.library.ports import LibraryDeps

logger = logging.getLogger(__name__)


async def embed_image(deps: LibraryDeps, work: AssetWork) -> None:
    assert work.working_jpeg is not None
    embedder = deps.ai.image_embedder
    emb = work.asset.embeddings
    models = work.asset.models or Models()
    work.asset.models = models
    models.visionModelVersion = embedder.model_version
    emb.imageModel = f"vision-multimodal:{embedder.model_version}"[:64]
    try:
        work.usage.visionCalls += 1
        work.image_vector = await embedder.embed_image(work.working_jpeg)
        emb.image = "ok"
        emb.imageRetries = 0
    except Exception as exc:  # noqa: BLE001 - scheduled for retry by the reconciler
        logger.warning("image vector pending for %s: %s", work.id, type(exc).__name__)
        work.image_vector = None
        emb.image = "pending"


async def embed_text(deps: LibraryDeps, work: AssetWork) -> None:
    embedder = deps.ai.text_embedder
    emb = work.asset.embeddings
    models = work.asset.models or Models()
    work.asset.models = models
    models.embedModel = embedder.model
    emb.textModel = embedder.model[:64]
    try:
        work.usage.embedCalls += 1
        work.text_vector = await embedder.embed_text(embedding_text(work.asset))
        emb.text = "ok"
    except Exception as exc:  # noqa: BLE001 - the asset stays searchable by keywords
        logger.warning("text vector failed for %s: %s", work.id, type(exc).__name__)
        work.text_vector = None
        emb.text = "failed"
