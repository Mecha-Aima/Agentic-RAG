"""Stand-in clients so retrieval logic is tested without Qdrant, Neo4j, Groq or the embedding model."""
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))


class FakeLLM:
    def __init__(self) -> None:
        self.prompts: list = []

    async def chat_completion(self, messages, temperature=0.3, json_mode=False) -> str:
        text = messages[-1]["content"]
        self.prompts.append(text)
        return "hypothetical pod passage" if "hypothetical paragraph" in text else "how do pods restart"


class FakeEmbed:
    async def embed_documents(self, texts):
        return [[float(i)] for i, _ in enumerate(texts)]


class FakeQdrant:
    def __init__(self) -> None:
        self.by_vector: dict = {}

    async def search(self, vector, limit=5):
        rows = self.by_vector.get(vector[0], [])
        return [SimpleNamespace(payload={"text": t, "metadata": {"filename": f}}) for t, f in rows][:limit]


class FakeNeo4j:
    def __init__(self) -> None:
        self.rows: list = []
        self.params: list = []

    async def query(self, cypher, params=None):
        self.params.append(params)
        return [{"text": t} for t in self.rows]


def _stub(name: str, **attrs) -> None:
    module = types.ModuleType(name)
    module.__dict__.update(attrs)
    sys.modules[name] = module


SETTINGS = SimpleNamespace(
    RETRIEVAL_USE_REWRITE=True, RETRIEVAL_USE_HYDE=True, RETRIEVAL_TOP_K=5, FUSION_TOP_N=8, RETRIEVAL_TIMEOUT_S=1.0
)
_stub("services.api.app.config", settings=SETTINGS)
_stub("services.api.app.clients.groq_llm", llm_client=FakeLLM())
_stub("services.api.app.clients.cpu_embed", embed_client=FakeEmbed())
_stub("services.api.app.clients.qdrant", qdrant_client=FakeQdrant())
_stub("services.api.app.clients.neo4j", neo4j_client=FakeNeo4j())


@pytest.fixture
def stack(monkeypatch):
    """Fresh stand-ins wired into the retriever module for one test."""
    from services.api.app.agents.nodes import retriever
    from services.api.app.enhancers import hyde, query_rewriter

    fakes = SimpleNamespace(llm=FakeLLM(), embed=FakeEmbed(), qdrant=FakeQdrant(), neo4j=FakeNeo4j())
    for module in (hyde, query_rewriter):
        monkeypatch.setattr(module, "llm_client", fakes.llm)
    monkeypatch.setattr(retriever, "embed_client", fakes.embed)
    monkeypatch.setattr(retriever, "qdrant_client", fakes.qdrant)
    monkeypatch.setattr(retriever, "neo4j_client", fakes.neo4j)
    for key, value in vars(SETTINGS).items():
        monkeypatch.setattr(retriever.settings, key, value)
    return fakes
