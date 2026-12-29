# Agentic-RAG

Agentic-RAG is a document question-answering backend that combines semantic search in Qdrant with entity and relationship search in Neo4j. A FastAPI endpoint streams agent progress and answers as newline-delimited JSON (NDJSON). Groq handles planning, answer generation, and graph extraction. The API and ingestion job use the same CPU embedding model, `BAAI/bge-small-en-v1.5`.

```text
Local PDFs or S3 → Ray Data → PDF parsing and chunking
                            ├─ CPU embeddings → Qdrant
                            └─ Groq extraction → Neo4j

Question → FastAPI → LangGraph → vector and graph retrieval → streamed answer
                          └────→ optional tool call
```

## Local development

Docker Compose defines the API, Postgres, Redis, Qdrant, Neo4j, and an optional one-shot ingestion job. Start with the backing services and retrieval tests. Run these commands from the repository root.

```bash
cp -n .env.example .env
docker compose config --quiet
docker compose up -d postgres redis qdrant neo4j
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r rag-core/services/api/requirements-dev.txt
make test
```

For API startup, a JWT-authenticated streaming request, and the PDF ingestion command, see the [local development guide](docs/LOCAL_DEVELOPMENT.md). It documents the fresh-stack issues that currently block an end-to-end PDF-to-answer run. Set `GROQ_API_KEY` in your local `.env` when testing with live Groq.

## Retrieval and chat

The agent searches Qdrant with the planner's query, a history-aware rewrite, and a hypothetical answer passage (HyDE). It searches Neo4j with the planner's query in parallel, then merges ranked results with reciprocal rank fusion. Each search has a timeout. The stream reports the query and hit counts before the answer.

Postgres stores conversation history. The semantic answer cache uses Qdrant, and the API connects to Redis and checks it on its readiness endpoint. The agent can also route requests to calculator, graph search, vector search, or web search tools.

See the [API guide](rag-core/services/api/README.md) for endpoints, retrieval settings, and the hit-rate evaluation.

## Repository guide

| Path | What to find there |
| --- | --- |
| [`rag-core/services/api/`](rag-core/services/api/README.md) | FastAPI routes, the LangGraph workflow, store clients, and retrieval tests |
| [`rag-core/pipelines/`](rag-core/pipelines/README.md) | PDF ingestion, vector and graph indexers, and the S3-to-Ray job handler |
| [`rag-core/libs/`](rag-core/libs/README.md) | Shared embeddings and Python helpers |
| [`rag-core/deploy/`](rag-core/deploy/README.md) | K3s manifests for the API, Qdrant, Redis, and the separate sandbox service |
| [`rag-core/infra/`](rag-core/infra/README.md) | Terraform for the AWS deployment |
| [`scripts/`](scripts/README.md) | Utilities for working with source documents |

The previous AWS deployment used a single EC2 host for K3s and Ray, with RDS Postgres, S3, and Neo4j AuraDB. It is shut down to avoid ongoing costs. The [AWS deployment notes](docs/AWS_DEPLOYMENT.md) describe the topology and how to rebuild it.
