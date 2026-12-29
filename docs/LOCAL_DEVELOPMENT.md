# Local development with Docker Compose

Run the commands from the repository root. You need Docker with Compose and a live Groq API key for LLM requests. The Dockerfiles select CPU-only PyTorch wheels for Linux ARM64 and x86-64. The first API startup downloads `BAAI/bge-small-en-v1.5`.

## Configure and start

```bash
cp -n .env.example .env
docker compose config --quiet
docker compose --profile ingest config --quiet
docker compose up -d postgres redis qdrant neo4j
```

Set `GROQ_API_KEY` and a local `JWT_SECRET_KEY` in `.env` before starting the API. Both the API and ingestion use `GROQ_MODEL` when set and default to `openai/gpt-oss-20b`. If Groq returns `model_not_found`, pick a model available to your key and recreate the API container. Compose supplies service hostnames for the four backing services. The example S3 bucket value can stay in place for local PDF ingestion and chat. Presigned uploads require a real S3 bucket and AWS credentials.

Compose waits for the backing-service health checks before starting the API. The API creates the Neo4j `entity_index` and the Qdrant `semantic_cache` collection on local startup, preserving existing data. The commands below also let you probe the four backing services directly.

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

To run the API on your host instead, leave the four backing services in Compose, create and activate a Python 3.11 virtual environment, then run `python -m pip install -r rag-core/services/api/requirements.txt` and `INITIALIZE_LOCAL_STORES=true make dev`. The host API and the Compose API both default to port 8000.

## Ingest a PDF and try chat

The ingestion job mounts `./data` read-only and uses the `fast` PDF strategy. See [known issues](#known-issues) before using its output.

```bash
mkdir -p data
# Copy a text-based PDF you can use for testing into data/.
docker compose run --rm --build ingest

TOKEN=$(docker compose exec -T api python -c "from jose import jwt; from services.api.app.config import settings; print(jwt.encode({'sub': 'demo'}, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM))")
curl -fsS -N http://localhost:8000/api/v1/chat/stream \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"message":"What does the document say about its main topic?"}'
```

A response can contain an `answer` even when retrieval failed. Check the retrieval status and API logs for skipped searches, then verify that the answer uses the expected source. A response can also include an NDJSON `error` event after HTTP 200.

## Verification

On Apple Silicon, both Compose configurations validated and all ten retrieval tests passed. The CPU API started against a fresh Compose project. The new Neo4j index reached `ONLINE` and the Qdrant cache collection used 384-dimensional cosine vectors. Repeating setup succeeded.

A cached-image smoke test extracted text from a synthetic PDF and passed it through the project chunker, embedder, graph extractor, and indexers. Authenticated chat searched three query variants, found four hits across the two stores, returned a citation to `smoke.pdf`, and served the repeat request from cache. The repeatable test used a Groq stub. A separate live Groq check with `openai/gpt-oss-20b` extracted entities and a relationship from the synthetic text and produced an answer citing the PDF.

## Known issues

The final Dockerfile revisions and the full Ray PDF job still need a clean build and runtime check. The cached CPU API image passed its dependency check after removing an unused build-time wheel package in a disposable container. The previous image failed during PDF loader import. The dependency fixes are in the Dockerfile and requirements, and the smoke test above used the cached images and exercised the pipeline components separately.

## Stop the stack

```bash
docker compose down
```

This stops and removes the Compose containers and network while preserving named database volumes.
