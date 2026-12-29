# Build from rag-core/:
#   docker build -f pipelines/Dockerfile -t rag-ingest:latest .
FROM python:3.11-slim-trixie

WORKDIR /app
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglib2.0-0t64 libmagic1 poppler-utils \
    && rm -rf /var/lib/apt/lists/*

COPY pipelines/requirements.txt ./pipelines/requirements.txt
COPY --from=ghcr.io/astral-sh/uv:0.9.27 /uv /bin/uv
COPY libs/embeddings/requirements-cpu.txt ./requirements-cpu.txt
RUN --mount=type=cache,target=/root/.cache/uv \
    UV_HTTP_TIMEOUT=120 uv pip install --system -r ./pipelines/requirements.txt -r requirements-cpu.txt \
    && uv pip uninstall --system wheel \
    && python -m pip check

RUN python -m nltk.downloader -q -e -d /usr/local/share/nltk_data \
    punkt punkt_tab averaged_perceptron_tagger averaged_perceptron_tagger_eng

COPY pipelines/ ./pipelines/
COPY libs/ ./libs/

ENTRYPOINT ["python", "-m", "pipelines.ingestion.main"]
