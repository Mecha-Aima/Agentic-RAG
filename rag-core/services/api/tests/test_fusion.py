from services.api.app.agents.fusion import rrf


def hits(*texts, source="vector"):
    return [{"text": t, "source": source} for t in texts]


def test_hit_found_by_several_searches_ranks_first():
    fused = rrf([hits("a", "b", "c"), hits("c", "d"), hits("c", source="graph")])
    assert [h["text"] for h in fused] == ["c", "a", "b", "d"]


def test_duplicates_merge_on_normalized_text():
    fused = rrf([hits("Pods  restart"), hits("pods restart", "other")])
    assert [h["text"] for h in fused] == ["Pods  restart", "other"]


def test_top_n_and_ties_keep_first_seen_order():
    fused = rrf([hits("x", "y"), hits("p", "q")], top_n=3)
    assert [h["text"] for h in fused] == ["x", "p", "y"]


def test_empty_input():
    assert rrf([]) == []
