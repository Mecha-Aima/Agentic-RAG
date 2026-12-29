# Build from repository root: rag-core/
#   docker build -f services/api/Dockerfile -t rag-api:latest .
FROM python:3.11-slim-trixie

WORKDIR /app
ENV PYTHONPATH=/app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY services/api/requirements.txt ./services/api/requirements.txt
COPY --from=ghcr.io/astral-sh/uv:0.9.27 /uv /bin/uv
COPY libs/embeddings/requirements-cpu.txt ./requirements-cpu.txt
RUN --mount=type=cache,target=/root/.cache/uv \
    UV_HTTP_TIMEOUT=120 uv pip install --system -r ./services/api/requirements.txt -r requirements-cpu.txt \
    && uv pip uninstall --system wheel \
    && python -m pip check

COPY services/api/ ./services/api/
COPY libs/ ./libs/

EXPOSE 8000
CMD ["uvicorn", "services.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
