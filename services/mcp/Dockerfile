# JagaRupa MCP server. Built by azd for ca-jr-mcp (linux/amd64); no secrets in the image.
# Build context is the repo root (azure.yaml) so the frozen tool contracts in contracts/mcp/
# ship with the image at /app/contracts/mcp; Dockerfile.dockerignore keeps the context small.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.12.15 /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

WORKDIR /app

COPY services/mcp/pyproject.toml services/mcp/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY services/mcp/ ./
COPY contracts/mcp/ ./contracts/mcp/
RUN uv sync --frozen --no-dev \
    && groupadd --system app \
    && useradd --system --gid app --home-dir /app --no-create-home app \
    && chown -R app:app /app

ENV PATH="/app/.venv/bin:$PATH" \
    MCP_CONTRACTS_DIR=/app/contracts/mcp
USER app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
