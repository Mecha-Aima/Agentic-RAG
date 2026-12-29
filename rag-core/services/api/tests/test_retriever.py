import asyncio
from types import SimpleNamespace

from services.api.app.agents.nodes import retriever

STATE = {
    "current_query": "pod restart policy",
    "messages": [
        {"role": "user", "content": "what are pods?"},
        {"role": "assistant", "content": "Pods are the smallest unit."},
        {"role": "user", "content": "how do they restart?"},
    ],
    "documents": [],
    "plan": [],
}


def run(state=STATE):
    return asyncio.run(retriever.retrieve_node(state))


def test_searches_every_variant_and_fuses(stack):
    stack.qdrant.by_vector = {
        0.0: [("restartPolicy: Always", "pods.pdf"), ("probes", "probes.pdf")],
        1.0: [("restartPolicy: Always", "pods.pdf")],
        2.0: [("CrashLoopBackOff", "debug.pdf")],
    }
    stack.neo4j.rows = ["Pod HAS restartPolicy"]
    out = run()
    assert out["documents"][0] == "restartPolicy: Always [Source: pods.pdf]"
    assert set(out["documents"]) == {
        "restartPolicy: Always [Source: pods.pdf]",
        "probes [Source: probes.pdf]",
        "CrashLoopBackOff [Source: debug.pdf]",
        "Pod HAS restartPolicy",
    }
    assert out["retrieval_trace"] == {"variants": 3, "hits": 5, "kept": 4, "failed": []}
    assert any("how do they restart?" in p for p in stack.llm.prompts)


def test_failed_and_slow_sources_are_skipped(stack, monkeypatch):
    async def boom(*args, **kwargs):
        raise RuntimeError("neo4j down")

    async def slow(*args, **kwargs):
        await asyncio.sleep(5)

    stack.qdrant.by_vector = {0.0: [("only vector", "a.pdf")]}
    monkeypatch.setattr(stack.neo4j, "query", boom)
    monkeypatch.setattr(stack.llm, "chat_completion", slow)
    monkeypatch.setattr(retriever.settings, "RETRIEVAL_TIMEOUT_S", 0.2)
    out = run()
    assert out["documents"] == ["only vector [Source: a.pdf]"]
    assert out["retrieval_trace"]["variants"] == 1
    assert out["retrieval_trace"]["failed"] == ["graph"]


def test_flags_off_means_single_query(stack, monkeypatch):
    monkeypatch.setattr(retriever.settings, "RETRIEVAL_USE_REWRITE", False)
    monkeypatch.setattr(retriever.settings, "RETRIEVAL_USE_HYDE", False)
    out = run()
    assert out["retrieval_trace"]["variants"] == 1
    assert stack.llm.prompts == []


def test_graph_query_is_lucene_escaped(stack):
    run({**STATE, "current_query": "what is k8s:pod (v1)?"})
    assert stack.neo4j.params[0]["query"] == r"what is k8s\:pod \(v1\)\?"


def test_fuses_indexer_and_legacy_payloads_with_missing_metadata(stack, monkeypatch):
    async def search(vector, limit):
        if vector[0] != 0.0:
            return []
        return [
            SimpleNamespace(payload={"text": "current passage", "filename": "current.pdf", "page": 2}),
            SimpleNamespace(payload={"text": "legacy passage", "metadata": {"filename": "legacy.pdf"}}),
            SimpleNamespace(payload={"text": "uncited passage", "metadata": None}),
        ]

    monkeypatch.setattr(stack.qdrant, "search", search)
    out = run()
    assert out["documents"] == [
        "current passage [Source: current.pdf]",
        "legacy passage [Source: legacy.pdf]",
        "uncited passage",
    ]
    assert out["retrieval_trace"]["failed"] == []


def test_vector_tool_cites_flat_and_legacy_points(stack, monkeypatch):
    from services.api.app.tools import vector_search

    async def search(vector, limit):
        return [
            SimpleNamespace(payload={"text": "current", "filename": "current.pdf", "page": 0}),
            SimpleNamespace(payload={"text": "legacy", "metadata": {"filename": "legacy.pdf", "page_number": 3}}),
        ]

    async def embed(query):
        return [1.0]

    monkeypatch.setattr(stack.qdrant, "search", search)
    monkeypatch.setattr(vector_search, "qdrant_client", stack.qdrant)
    monkeypatch.setattr(vector_search.embed_client, "embed_query", embed, raising=False)
    result = asyncio.run(vector_search.search_vector_tool("query"))
    assert "[Source: current.pdf, Page: 0]" in result
    assert "[Source: legacy.pdf, Page: 3]" in result
