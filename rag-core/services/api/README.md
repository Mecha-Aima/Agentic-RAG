# RAG API

The FastAPI service runs a LangGraph workflow for authenticated chat. It stores messages in Postgres, loads a shared CPU embedding model at startup, and uses Groq for language model calls. See the [local development guide](../../../docs/LOCAL_DEVELOPMENT.md) for startup and a sample request.

## Endpoints

| Route | Behavior |
| --- | --- |
| `GET /health/liveness` | Reports that the API is serving requests. |
| `GET /health/readiness` | Pings Redis and checks that the Neo4j driver was initialized. Use a direct database probe to verify Neo4j connectivity. |
| `POST /api/v1/chat/stream` | Accepts `message` and an optional `session_id`. Requires a bearer JWT and returns an NDJSON stream with `status`, `answer`, or `error` events. Reuse the session ID for follow-ups. |
| `POST /api/v1/upload/generate-presigned-url` | Requires a bearer JWT. Returns an S3 upload URL for the configured bucket. |

## Retrieval

1. The planner produces a standalone query or chooses a tool. The retrieval path can add a history-aware rewrite and a hypothetical answer passage (HyDE).
2. The retriever deduplicates the variants, embeds them together, then searches Qdrant per variant and Neo4j with the planner's query. Searches run concurrently and failures are logged and skipped.
3. Reciprocal rank fusion combines the results by passage text, adding `1 / (60 + rank)` for each ranked list that contains a passage. The responder receives the highest-ranked passages.

| Setting | Default |
| --- | --- |
| `RETRIEVAL_USE_REWRITE` and `RETRIEVAL_USE_HYDE` | `true` |
| `RETRIEVAL_TOP_K` | 5 hits per search |
| `FUSION_TOP_N` | 8 retained passages |
| `RETRIEVAL_TIMEOUT_S` | 8 seconds per bounded operation |

Disable both query enhancements to compare a single vector query plus graph search with the default multi-query path. For the full environment settings, see [`app/config.py`](app/config.py) and the [root environment example](../../../.env.example).

## Tests and evaluation

From the repository root, run `python -m pip install -r rag-core/services/api/requirements-dev.txt` and `make test`. These unit tests use stand-in clients for the LLM, embedding model, and stores.

For a corpus with working retrieval, set each `source` in [`eval/questions.jsonl`](eval/questions.jsonl) to a substring of the expected filename. Rebuild the API image after editing the file, then run:

```bash
docker compose exec api python -m services.api.eval.hit_at_k
```

The evaluation reports the fraction of questions whose expected source appears in the returned passages, once per retrieval setting. It measures retrieval hits rather than answer quality.
