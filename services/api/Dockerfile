# JagaRupa api (FastAPI). Built by azd for ca-jr-api (linux/amd64); no secrets in the image.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_HTTP_TIMEOUT=300 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/srv/jr/services/api/.venv

# Build context is the repo root (azure.yaml): the image mirrors the repo layout so code that reads
# repo-root `contracts/` and `infra/data/blocklists/` (SERVICE_ROOT.parents[1]) finds them.
WORKDIR /srv/jr/services/api

COPY services/api/pyproject.toml services/api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY services/api/ ./
COPY contracts/ /srv/jr/contracts/
COPY infra/data/blocklists/ /srv/jr/infra/data/blocklists/
RUN uv sync --frozen --no-dev \
    && groupadd --system app \
    && useradd --system --gid app --home-dir /srv/jr --no-create-home app \
    && chown -R app:app /srv/jr

ENV PATH="/srv/jr/services/api/.venv/bin:$PATH" \
    U2NET_HOME=/opt/models

# Segmenter weights are fetched at build time with pinned sha256 (no runtime download, feature 003).
RUN mkdir -p /opt/models \
    && python -m scripts.fetch_segmenter_models \
    && chown -R app:app /opt/models

# 016: git SHA of this image (azure.yaml buildArgs from JR_IMAGE_TAG); keys the post-deploy eval gate.
ARG CODE_VERSION=""
ENV CODE_VERSION=${CODE_VERSION}

USER app

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
