# Document ingestion

The [Ray Data entry point](ingestion/main.py) reads binary PDF files with their paths, extracts text using Unstructured, and splits the text into overlapping chunks. From the same chunked dataset it computes CPU embeddings and extracts entities and relationships with Groq. The driver streams the two result sets to their indexers in batches.

| Module | Responsibility |
| --- | --- |
| [`ingestion/loaders/pdf.py`](ingestion/loaders/pdf.py) and [`ingestion/chunking/splitter.py`](ingestion/chunking/splitter.py) | Parse PDFs and split text into chunks. The current entry point calls the PDF loader. |
| [`ingestion/embedding/compute.py`](ingestion/embedding/compute.py) | Embed chunk text with the same 384-dimensional CPU model as the API. |
| [`ingestion/graph/extractor.py`](ingestion/graph/extractor.py) | Ask Groq for JSON nodes and edges using the vocabulary in [`schema.py`](ingestion/graph/schema.py). |
| [`ingestion/indexing/qdrant.py`](ingestion/indexing/qdrant.py) | Create the cosine collection if missing and write vectors with chunk text and source fields. Each write generates a new point ID. |
| [`ingestion/indexing/neo4j.py`](ingestion/indexing/neo4j.py) | Merge entities by name and relationships by source, target, and type. |

## Run the job

From the repository root, place text-based PDFs in `data/` and run `docker compose run --rm ingest`. Compose mounts that directory at `/data` and sets `PDF_STRATEGY=fast`. The [local development guide](../../docs/LOCAL_DEVELOPMENT.md#known-issues) records the current image startup and retrieval blockers.

To run outside Compose, install [`requirements.txt`](requirements.txt), export the settings below, and run one of these commands from `rag-core/`:

```bash
python -m pipelines.ingestion.main /path/to/pdfs
python -m pipelines.ingestion.main s3://my-bucket/documents/
python -m pipelines.ingestion.main my-bucket documents/
```

The module calls `ray.init()`, which can start a local Ray instance or join a configured cluster. S3 input requires AWS credentials with read access. The entry point sets chunk size and batch parameters in Python. [`ingestion/config.yaml`](ingestion/config.yaml) is a reference file that the entry point does not load.

| Settings | Purpose |
| --- | --- |
| `QDRANT_HOST`, `QDRANT_PORT`, `QDRANT_COLLECTION` | Vector destination. Use the same collection name in the API and ingestion. |
| `NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD` | Graph destination and credentials. |
| `GROQ_API_KEY`, optional `GROQ_MODEL` | Graph extraction. The default model is `llama-3.3-70b-versatile`. |
| `PDF_STRATEGY` | Unstructured parsing strategy. The loader defaults to `hi_res` outside Compose. |

## S3-triggered jobs

[`jobs/s3_event_handler.py`](jobs/s3_event_handler.py) handles S3 `ObjectCreated` notifications and submits the bucket and object key to the Ray Job Submission API. The Ray host needs the source tree at `RAG_CODE_ROOT` (default `/opt/rag-core`), a Python interpreter, and environment settings for S3, Groq, and the two stores. The Lambda uses `RAY_ADDRESS` as the job API URL. See the [AWS deployment notes](../../docs/AWS_DEPLOYMENT.md) for the infrastructure.
