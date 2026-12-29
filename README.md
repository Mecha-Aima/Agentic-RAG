# Agentic-RAG

Production-oriented **Agentic Retrieval-Augmented Generation (RAG)** platform that combines:

- **Vector retrieval** (Qdrant + dense embeddings)
- **Graph retrieval** (Neo4j knowledge graph)
- **Agent orchestration** (LangGraph workflow)
- **Streaming chat API** (FastAPI)
- **Event-driven ingestion** (S3 → Lambda → Ray Data job)
- **LLM** via Groq (Llama 3.3 70B) for planning, answers and graph extraction, with CPU embeddings (`BAAI/bge-small-en-v1.5`)

The repository is organized around `rag-core/` (application code), with root-level tooling for local development (`docker-compose.yml`, `.env.example`, `Makefile`).

> **Status:** the AWS deployment is shut down to avoid ongoing cost; [docs/AWS_DEPLOYMENT.md](docs/AWS_DEPLOYMENT.md) covers what it built and why. The whole stack runs locally with Docker Compose (below).

---

## What this project does

This system ingests documents from object storage, transforms them into:

1. **Semantic chunks and embeddings** for similarity search in Qdrant
2. **Entities and relationships** for graph exploration in Neo4j

At query time, the API agent can combine vector context, graph context, and optional tools (web search, calculator, sandboxed Python execution) to produce grounded answers.

---

## Architecture at a glance

### Ingestion path

`S3 documents` → `Ray ingestion pipeline` → `Chunking/metadata` →  
`Embedding branch` → `Qdrant upsert`  
`Graph extraction branch` → `Neo4j MERGE`

### Query path

`Client` → `FastAPI /api/v1/chat/stream` → `LangGraph nodes (planner/tool/retriever/responder)` →  
`Qdrant + Neo4j (+ optional tools)` → `streamed NDJSON answer`

### How retrieval works

The retriever searches with several versions of the question at once and merges what comes back.

```text
question ─┬─ planner's query ───────────┬─ vector search (Qdrant)
          ├─ rewrite using chat history ┼─ vector search
          ├─ HyDE passage ──────────────┴─ vector search
          └─ planner's query ──────────── graph search (Neo4j)
                                   │
                    reciprocal rank fusion (top 8) → responder
```

1. The rewrite and the HyDE passage are made with two parallel Groq calls. A follow-up like "how do they restart?" becomes a standalone query.
2. All searches run concurrently. Each has a timeout, and a search that fails or runs over is skipped, so one slow store never blocks the answer.
3. Reciprocal rank fusion scores each passage by the sum of `1 / (60 + rank)` over every list it appears in, so passages several searches agree on rise to the top.
4. The stream reports what happened, for example `Searched 3 queries across vector and graph: 14 hits, 8 kept after fusion`.

Set `RETRIEVAL_USE_REWRITE=false` and `RETRIEVAL_USE_HYDE=false` to fall back to a single query. To measure the difference on your own documents, edit `rag-core/services/api/eval/questions.jsonl` so each `source` matches part of the file name that answers it, then run:

```bash
docker compose exec api python -m services.api.eval.hit_at_k
```

Tests use stand-in clients, so they need only pytest: `pip install -r rag-core/services/api/requirements-dev.txt && make test`.

---

## Repository structure

```text
.
├── docker-compose.yml          # Local stack: databases, API, and an ingest job
├── docs/AWS_DEPLOYMENT.md      # What the Terraform built and why it is shut down
├── .env.example                # Example environment configuration
├── scripts/                    # Utilities (S3 bulk upload, docs scraping)
└── rag-core/
    ├── services/
    │   ├── api/                # FastAPI app, agent graph, tools, clients
    │   ├── sandbox/            # Isolated Python execution service
    │   └── gateway/            # Redis Lua rate limit script
    ├── pipelines/              # Ray ingestion + Lambda job handlers
    ├── libs/                   # Shared embeddings/schemas/retry/utils
    ├── deploy/                 # Kubernetes manifests (K3s on the EC2 host)
    └── infra/terraform/        # AWS infrastructure as code
```

---

## Core components

- **API service** (`rag-core/services/api`)
  - Streaming chat endpoint
  - JWT-protected routes
  - Semantic cache (Redis)
  - Conversation memory (Postgres)
  - Agent tool calling (vector search, graph search, web, calculator, sandbox)

- **Ingestion pipeline** (`rag-core/pipelines/ingestion`)
  - Reads files from S3
  - Parses/chunks documents
  - Generates embeddings with `BAAI/bge-small-en-v1.5`
  - Extracts graph entities/edges using Groq JSON output
  - Writes to Qdrant and Neo4j

- **Sandbox service** (`rag-core/services/sandbox`)
  - Executes Python in a separate process with timeout controls
  - Intended to run in an isolated network boundary

---

## Design notes: running it cheaply

The original design served the LLM and embeddings with Ray Serve and vLLM. To fit a free-tier budget, the current version:

- calls Groq for the LLM instead of hosting a model,
- computes query embeddings on CPU inside the API process,
- runs on one EC2 `t3.micro` with K3s (API, Qdrant, Redis, sandbox) and a single-node Ray head for ingestion,
- keeps Postgres on RDS `db.t3.micro`, documents in S3 and the graph on Neo4j AuraDB Free,
- sets an AWS Budgets alert at $1 a month.

---

## Run it locally with Docker Compose

Needs Docker and a Groq API key. The first build downloads PyTorch and the embedding model, so it takes a while.

```bash
cp .env.example .env              # set GROQ_API_KEY; the rest works as is for local use
docker compose up -d --build      # Postgres, Redis, Qdrant, Neo4j and the API on :8000

mkdir -p data && cp /path/to/your/*.pdf data/
docker compose run --rm ingest    # parses, embeds and graphs ./data into Qdrant and Neo4j

TOKEN=$(docker compose exec -T api python -c "from jose import jwt; from services.api.app.config import settings; print(jwt.encode({'sub': 'demo'}, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM))")
curl -N -X POST localhost:8000/api/v1/chat/stream \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"message": "What do these documents say about X?"}'
```

The chat endpoint streams NDJSON: a `status` line per agent step, then the `answer`. Locally, ingestion parses PDFs with unstructured's `fast` strategy (`PDF_STRATEGY`) instead of OCR, and the upload endpoint, which issues S3 URLs, stays unused. Neo4j's browser is at `localhost:7474` (`neo4j` / `mypassword`) for a look at the extracted graph.

## Local development quickstart (API outside Docker)

### 1) Start infrastructure dependencies

From repository root:

```bash
docker compose up -d
```

Starts local:
- Postgres (`localhost:5432`)
- Redis (`localhost:6379`)
- Qdrant (`localhost:6333`)
- Neo4j (`localhost:7474`, Bolt `localhost:7687`)

### 2) Configure environment

```bash
cp .env.example .env
```

Set required values in `.env` (at minimum: database, Neo4j password, S3 bucket, Groq API key, JWT secret).

### 3) Install API dependencies

```bash
cd rag-core/services/api
pip install -r requirements.txt
```

### 4) Run API

From `rag-core/`:

```bash
uvicorn services.api.main:app --reload --host 0.0.0.0 --port 8000 --env-file ../.env
```

Shortcut from the repository root: `make up`, `make install`, `make dev`.

Health endpoints:
- `GET /health/liveness`
- `GET /health/readiness`

---

## Key environment variables

| Area | Variables |
|------|-----------|
| App/runtime | `ENV`, `LOG_LEVEL` |
| Auth | `JWT_SECRET_KEY`, `JWT_ALGORITHM` |
| Postgres | `DATABASE_URL` |
| Redis | `REDIS_URL` |
| Qdrant | `QDRANT_HOST`, `QDRANT_PORT`, `QDRANT_COLLECTION` |
| Neo4j | `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` |
| AWS/S3 | `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `S3_BUCKET_NAME` |
| LLM/tooling | `GROQ_API_KEY`, `TAVILY_API_KEY` |
| Retrieval | `RETRIEVAL_USE_REWRITE`, `RETRIEVAL_USE_HYDE`, `RETRIEVAL_TOP_K`, `FUSION_TOP_N`, `RETRIEVAL_TIMEOUT_S` |

> Keep API and ingestion configuration aligned (especially Qdrant collection and Neo4j credentials), or retrieval will not see newly ingested data.

---

## Running ingestion

From `rag-core/`:

```bash
python -m pipelines.ingestion.main <bucket> <prefix>
```

This scans `s3://<bucket>/<prefix>`, processes files, and updates both Qdrant and Neo4j. With one argument it takes a local folder or a full URI instead (`python -m pipelines.ingestion.main ./data`). It runs as a Ray Data job: submitted through the Ray job API it joins that cluster, and run directly it starts a local Ray. Its dependencies are in `rag-core/pipelines/requirements.txt`.

For event-driven ingestion in AWS, use `pipelines/jobs/s3_event_handler.py` with S3 notifications and Ray Job Submission API.

---

## Deployment options

- **Terraform (AWS)**: `rag-core/infra/terraform/` (`make infra`). Creates a VPC, one EC2 `t3.micro` that installs K3s and a Ray head on boot, RDS Postgres, an S3 bucket with a Lambda that submits a Ray ingestion job for each new object, ECR repositories for the API and sandbox images, IAM roles and a budget alert.
- **Kubernetes manifests**: `rag-core/deploy/k8s/` (`make deploy`). API, Qdrant, Redis and the sandbox with its network policy, applied to K3s on the EC2 host.
- **Neo4j** runs outside AWS on AuraDB Free.

All of this creates billable resources, which is why the deployment is currently shut down. Details: [docs/AWS_DEPLOYMENT.md](docs/AWS_DEPLOYMENT.md).

---

## Security notes

- Do not commit secrets; use environment variables and Kubernetes Secrets.
- Keep sandbox service isolated (network policy + strict exposure).
- JWT is required for protected API routes.
- Graph retrieval uses parameterized Cypher patterns to reduce injection risk.

---

## Additional documentation

- `rag-core/README.md` — core architecture summary
- `rag-core/pipelines/README.md` — ingestion and jobs
- `rag-core/deploy/README.md` — Kubernetes deployment wiring
- `rag-core/infra/README.md` — Terraform infrastructure details
- `rag-core/libs/README.md` — shared library modules
- `scripts/README.md` — utility scripts
