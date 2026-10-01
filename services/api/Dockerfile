# JagaRupa api (FastAPI). Built by azd for ca-jr-api (linux/amd64); no secrets in the image.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_HTTP_TIMEOUT=300 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .
RUN uv sync --frozen --no-dev \
    && groupadd --system app \
    && useradd --system --gid app --home-dir /app --no-create-home app \
    && chown -R app:app /app

ENV PATH="/app/.venv/bin:$PATH" \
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
