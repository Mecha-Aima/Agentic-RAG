# Build from rag-core/:
#   docker build -f pipelines/Dockerfile -t rag-ingest:latest .
FROM python:3.11-slim

WORKDIR /app
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    libmagic1 poppler-utils \
    && rm -rf /var/lib/apt/lists/*

COPY pipelines/requirements.txt ./pipelines/requirements.txt
RUN pip install --no-cache-dir -r ./pipelines/requirements.txt

COPY pipelines/ ./pipelines/
COPY libs/ ./libs/

ENTRYPOINT ["python", "-m", "pipelines.ingestion.main"]
