# pipelines/ingestion/main.py
import logging
import os
from typing import Any, Dict

import ray
from pipelines.ingestion.chunking.splitter import split_text
from pipelines.ingestion.embedding.compute import BatchEmbedder
from pipelines.ingestion.graph.extractor import GraphExtractor
from pipelines.ingestion.indexing.neo4j import Neo4jIndexer
from pipelines.ingestion.indexing.qdrant import QdrantIndexer
from pipelines.ingestion.loaders.pdf import parse_pdf_bytes

ray.init()  # joins RAY_ADDRESS when submitted as a Ray job, else starts a local Ray

logger = logging.getLogger(__name__)


def process_batch(batch: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ray Data transformation: parse files and chunk text.
    """
    results = []

    for i, content in enumerate(batch["bytes"]):
        path = batch.get("path", batch.get("filename", [""] * len(batch["bytes"])))[i]
        filename = os.path.basename(path) if path else f"object_{i}"
        raw_text, metadata = parse_pdf_bytes(content, filename)
        chunks = split_text(raw_text, chunk_size=512, overlap=50)
        for chunk in chunks:
            chunk["metadata"].update(metadata)
            results.append(chunk)

    return {"text": [r["text"] for r in results], "metadata": [r["metadata"] for r in results]}


def write_rows(ds: Any, indexer: Any, size: int = 256) -> None:
    """Stream dataset rows to an indexer in batches from the driver."""
    rows = []
    for row in ds.iter_rows():
        rows.append(dict(row))
        if len(rows) == size:
            indexer.write(rows)
            rows = []
    if rows:
        indexer.write(rows)


def main(paths: str) -> None:
    """Ingest PDFs from an s3:// URI or a local folder into Qdrant and Neo4j."""
    ds = ray.data.read_binary_files(paths=paths, include_paths=True)

    chunked_ds = ds.map_batches(
        process_batch,
        batch_size=10,
        num_cpus=1,
    ).materialize()

    vector_ds = chunked_ds.map_batches(
        BatchEmbedder,
        concurrency=1,
        num_gpus=0,
        batch_size=32,
    )

    graph_ds = chunked_ds.map_batches(
        GraphExtractor,
        concurrency=1,
        num_gpus=0,
        batch_size=2,
    )

    write_rows(vector_ds, QdrantIndexer())
    write_rows(graph_ds, Neo4jIndexer())

    print("Ingestion Job Completed Successfully.")


if __name__ == "__main__":
    import sys

    main(f"s3://{sys.argv[1]}/{sys.argv[2]}" if len(sys.argv) == 3 else sys.argv[1])
