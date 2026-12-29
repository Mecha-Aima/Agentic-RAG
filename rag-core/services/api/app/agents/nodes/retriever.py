import asyncio
import logging
import re
from typing import Any, Awaitable, Dict, List, Optional

from services.api.app.agents.fusion import Hit, rrf
from services.api.app.agents.state import AgentState
from services.api.app.clients.cpu_embed import embed_client
from services.api.app.clients.neo4j import neo4j_client
from services.api.app.clients.qdrant import qdrant_client
from services.api.app.clients.qdrant_payload import source_fields
from services.api.app.config import settings
from services.api.app.enhancers.hyde import generate_hypothetical_document
from services.api.app.enhancers.query_rewriter import rewrite_query

logger = logging.getLogger(__name__)

GRAPH_CYPHER = """
CALL db.index.fulltext.queryNodes("entity_index", $query) YIELD node, score
MATCH (node)-[r]->(neighbor)
RETURN node.name + ' ' + type(r) + ' ' + neighbor.name as text
LIMIT $limit
"""
LUCENE_SPECIAL = re.compile(r'(&&|\|\||[+\-!(){}\[\]^"~*?:\\/])')


async def _guarded(coro: Awaitable[Any], name: str) -> Optional[Any]:
    """Await with the retrieval timeout; None (logged) if it fails or runs over."""
    try:
        return await asyncio.wait_for(coro, timeout=settings.RETRIEVAL_TIMEOUT_S)
    except Exception as e:
        logger.warning(f"Retrieval step '{name}' skipped: {e!r}")
        return None


async def _skip() -> None:
    return None


def _content(message: Any) -> str:
    return message.content if hasattr(message, "content") else message["content"]


async def _variants(state: AgentState) -> List[str]:
    """The planner's query, a history-aware rewrite and a HyDE passage, deduplicated."""
    query = state["current_query"]
    messages = state.get("messages") or []
    history = [{"role": m["role"], "content": m["content"]} for m in messages[:-1] if isinstance(m, dict)]
    question = _content(messages[-1]) if messages else query
    rewrite = rewrite_query(question, history) if settings.RETRIEVAL_USE_REWRITE else _skip()
    hyde = generate_hypothetical_document(query) if settings.RETRIEVAL_USE_HYDE else _skip()
    extra = await asyncio.gather(_guarded(rewrite, "rewrite"), _guarded(hyde, "hyde"))
    return list(dict.fromkeys(v.strip() for v in (query, *extra) if v and v.strip()))


async def _vector_hits(vector: List[float]) -> List[Hit]:
    results = await qdrant_client.search(vector=vector, limit=settings.RETRIEVAL_TOP_K)
    hits: List[Hit] = []
    for result in results:
        payload = result.payload or {}
        text = payload.get("text")
        if not isinstance(text, str) or not text.strip():
            continue
        filename, _ = source_fields(payload)
        if filename:
            text = f"{text} [Source: {filename}]"
        hits.append({"text": text, "source": "vector"})
    return hits


async def _graph_hits(query: str) -> List[Hit]:
    rows = await neo4j_client.query(
        GRAPH_CYPHER, {"query": LUCENE_SPECIAL.sub(r"\\\1", query), "limit": settings.RETRIEVAL_TOP_K}
    )
    return [{"text": row["text"], "source": "graph"} for row in rows]


async def retrieve_node(state: AgentState) -> Dict:
    """Search vector and graph stores with several query variants in parallel and fuse the hits with RRF."""
    variants = await _variants(state)
    vectors = await _guarded(embed_client.embed_documents(variants), "embed") or []
    searches = {f"vector:{i}": _vector_hits(v) for i, v in enumerate(vectors)}
    searches["graph"] = _graph_hits(state["current_query"])
    results = await asyncio.gather(*(_guarded(coro, name) for name, coro in searches.items()))

    lists = [hits for hits in results if hits]
    fused = rrf(lists, top_n=settings.FUSION_TOP_N)
    trace = {
        "variants": len(variants),
        "hits": sum(len(hits) for hits in lists),
        "kept": len(fused),
        "failed": [name for name, hits in zip(searches, results) if hits is None],
    }
    logger.info(f"Retrieval: {trace}")
    return {"documents": [hit["text"] for hit in fused], "retrieval_trace": trace}
