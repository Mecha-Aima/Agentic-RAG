# Local development with Docker Compose

Run the commands from the repository root. You need Docker with Compose and a live Groq API key for LLM requests. The first API build installs PyTorch, and startup downloads `BAAI/bge-small-en-v1.5`.

## Configure and start

```bash
cp -n .env.example .env
docker compose config --quiet
docker compose --profile ingest config --quiet
docker compose up -d postgres redis qdrant neo4j
```

Set `GROQ_API_KEY` and a local `JWT_SECRET_KEY` in `.env` before starting the API. Compose supplies service hostnames for the four backing services. The example S3 bucket value can stay in place for local PDF ingestion and chat. Presigned uploads require a real S3 bucket and AWS credentials.

Check the services directly before starting the API. Compose can report a container running before the application inside it accepts connections. Retry a probe if the service is still starting.

```bash
docker compose exec -T postgres pg_isready -h 127.0.0.1 -U ragadmin -d rag_db
docker compose exec -T redis redis-cli ping
curl -fsS http://localhost:6333/collections
docker compose exec -T neo4j cypher-shell -u neo4j -p mypassword 'RETURN 1 AS ok'
docker compose up -d --build api
curl -fsS http://localhost:8000/health/liveness
curl -fsS http://localhost:8000/health/readiness
```

Use `docker compose logs --tail 100 api` if startup is slow or fails. The Compose file publishes ports on the host and uses development database credentials. Run it on a trusted development machine.

To run the API on your host instead, leave the four backing services in Compose, create and activate a Python 3.11 virtual environment, then run `python -m pip install -r rag-core/services/api/requirements.txt` and `make dev`. The host API and the Compose API both default to port 8000.

## Ingest a PDF and try chat

The ingestion job mounts `./data` read-only and uses the `fast` PDF strategy. See [known issues](#known-issues) before using its output.

```bash
mkdir -p data
# Copy a text-based PDF you can use for testing into data/.
docker compose run --rm ingest

TOKEN=$(docker compose exec -T api python -c "from jose import jwt; from services.api.app.config import settings; print(jwt.encode({'sub': 'demo'}, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM))")
curl -fsS -N http://localhost:8000/api/v1/chat/stream \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message":"What does the document say about its main topic?"}'
```

A response can contain an `answer` even when retrieval failed. Check the retrieval status and API logs for skipped searches, then verify that the answer uses the expected source. A response can also include an NDJSON `error` event after HTTP 200.

## Known issues

The local smoke test ran on Apple Silicon with Docker Desktop. Compose validation, all four backing-service probes, and eight retrieval unit tests passed. A temporary CPU-only API build passed liveness, readiness, JWT authentication, and chat history persistence with a local Groq stub. The default API build was stopped during slow dependency downloads, and live Groq was untested.

| Symptom | What the smoke test found |
| --- | --- |
| Ingestion exits before parsing a PDF | The original image built, but importing OpenCV failed on missing `libGL.so.1`. Adding runtime libraries in a disposable container exposed missing `matplotlib`. A separate import check found that the resolved PyArrow build required NumPy 2 while ingestion pins NumPy below 2. |
| Qdrant has points but retrieval returns zero vector hits | The indexer writes a top-level `filename`. The retriever reads `metadata.filename` and skips searches that raise `KeyError('metadata')`. |
| Graph search is skipped | Fresh Neo4j lacks the `entity_index` full-text index used by the API. Direct graph writes succeeded. |
| Semantic caching logs failed reads and writes | Fresh Qdrant lacks the `semantic_cache` collection used by the API. |
| Image builds download CUDA packages on Apple Silicon | The default dependency resolution selected a CUDA-enabled PyTorch wheel even though the application runs embeddings on CPU. |

## Stop the stack

```bash
docker compose down
```

This stops and removes the Compose containers and network while preserving named database volumes.
