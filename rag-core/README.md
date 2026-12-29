# Application source

`rag-core/` contains the application, ingestion jobs, shared Python code, and cloud deployment definitions. The API and ingestion share a CPU embedding model so query vectors and indexed vectors use the same representation.

| Path | Role |
| --- | --- |
| [`services/api/`](services/api/README.md) | FastAPI routes, LangGraph workflow, retrieval, and chat history |
| [`services/sandbox/`](services/sandbox/) | Separate Python execution service and its network policy |
| [`services/gateway/`](services/gateway/) | Redis Lua rate-limiting script |
| [`pipelines/`](pipelines/README.md) | Ray Data ingestion and S3-triggered job submission |
| [`libs/`](libs/README.md) | Shared embeddings, schemas, and helpers |
| [`deploy/`](deploy/README.md) | Kubernetes manifests |
| [`infra/`](infra/README.md) | Terraform definitions for AWS |

Run Python modules from this directory or put it on `PYTHONPATH` so the `services`, `pipelines`, and `libs` imports resolve. Local Compose commands run from the [repository root](../README.md).
