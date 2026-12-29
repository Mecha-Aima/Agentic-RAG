"""Compare hit@k of single-query and multi-query fused retrieval on your ingested docs.

Run inside the API container: docker compose exec api python -m services.api.eval.hit_at_k
Each line of questions.jsonl is {"question": ..., "source": part of the file name that answers it}.
"""
import asyncio
import json
import sys
from pathlib import Path
from typing import Dict, List

from services.api.app.agents.nodes.retriever import retrieve_node
from services.api.app.clients.cpu_embed import embed_client
from services.api.app.clients.groq_llm import llm_client
from services.api.app.clients.neo4j import neo4j_client
from services.api.app.config import settings


async def hit_rate(rows: List[Dict[str, str]], multi: bool) -> float:
    """Share of questions whose expected file appears in the fused results."""
    settings.RETRIEVAL_USE_REWRITE = settings.RETRIEVAL_USE_HYDE = multi
    hits = 0
    for row in rows:
        state = {"current_query": row["question"], "messages": [{"role": "user", "content": row["question"]}], "documents": [], "plan": []}
        docs = (await retrieve_node(state))["documents"]
        hits += any(row["source"].lower() in doc.lower() for doc in docs)
    return hits / len(rows)


async def main(path: Path) -> None:
    """Run both settings over the question file and print the two hit rates."""
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    await embed_client.start()
    await llm_client.start()
    neo4j_client.connect()
    try:
        single, fused = await hit_rate(rows, False), await hit_rate(rows, True)
    finally:
        await neo4j_client.close()
    print(f"hit@{settings.FUSION_TOP_N} over {len(rows)} questions: single query {single:.0%}, multi-query fusion {fused:.0%}")


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("questions.jsonl")))
