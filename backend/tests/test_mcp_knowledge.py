import pytest
from app.database import init_raw_sqlite, get_raw_connection
from app.tools.knowledge_server import (
    store_knowledge_node,
    search_knowledge_hybrid,
    get_knowledge_node,
    promote_knowledge_rule,
)


@pytest.fixture(autouse=True)
def setup_knowledge_db():
    init_raw_sqlite()
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM knowledge_nodes;")
    cursor.execute("DELETE FROM knowledge_fts;")
    try:
        cursor.execute("DELETE FROM vec_knowledge_nodes;")
    except Exception:
        pass
    conn.commit()
    conn.close()


def test_store_and_get_knowledge_node():
    res = store_knowledge_node(
        title="AST Syntax Compilation Gate",
        category="CODE_SAFETY",
        summary="Always verify Python AST before writing files to prevent syntax corruption.",
        full_content="Use ast.parse() on patched code and automatically rollback to .aios_bak if SyntaxError occurs.",
        confidence_level="C1_CANDIDATE",
        source_project_id="aios-core",
    )

    assert res["status"] == "STORED"
    node_id = res["node_id"]

    # Verify retrieval
    node = get_knowledge_node(node_id)
    assert node is not None
    assert node["title"] == "AST Syntax Compilation Gate"
    assert node["category"] == "CODE_SAFETY"
    assert node["confidence_level"] == "C1_CANDIDATE"
    assert "ast.parse()" in node["full_content"]


def test_search_knowledge_hybrid():
    # Insert multiple distinct rules
    store_knowledge_node(
        title="Token Budget Tier 0 Law",
        category="TOKEN_ECONOMY",
        summary="Deterministic patterns must bypass LLM execution at zero cost.",
        full_content="Git status, branch, and syntax checks should execute deterministically via Tier 0.",
        confidence_level="C3_LAW",
    )
    store_knowledge_node(
        title="FastMCP Worktree Isolation",
        category="INFRASTRUCTURE",
        summary="Every agent task must execute in an isolated git branch.",
        full_content="Never allow agents to commit directly to main without founder approval gate.",
        confidence_level="C2_VALIDATED",
    )

    # Hybrid Search for "token cost zero"
    results = search_knowledge_hybrid(query="zero token cost deterministic", top_k=3)
    assert len(results) >= 1
    assert any("Token Budget" in r["title"] for r in results)
    assert all("rrf_score" in r for r in results)

    # Hybrid Search for "git worktree main branch"
    git_results = search_knowledge_hybrid(query="git branch isolated task", top_k=3)
    assert len(git_results) >= 1
    assert any("Worktree" in r["title"] for r in git_results)


def test_promote_knowledge_rule_lifecycle():
    res = store_knowledge_node(
        title="Prefix Caching Strategy",
        category="TOKEN_OPTIMIZATION",
        summary="Place system prompts and schemas at the start of the prompt for cache hits.",
        full_content="Prompt caching reduces input token costs by up to 90%.",
        confidence_level="C1_CANDIDATE",
    )
    node_id = res["node_id"]

    # Attempt illegal leap from C1 to C3 without override
    with pytest.raises(ValueError, match="requires founder override"):
        promote_knowledge_rule(node_id, "C3_LAW", rationale="Skip step", override_by_founder=False)

    # Valid promotion: C1 -> C2
    p1 = promote_knowledge_rule(node_id, "C2_VALIDATED", rationale="Observed 5 successful runs.")
    assert p1["status"] == "PROMOTED"
    assert p1["new_confidence"] == "C2_VALIDATED"

    # Valid promotion: C2 -> C3
    p2 = promote_knowledge_rule(node_id, "C3_LAW", rationale="Proven over 1 month in production.")
    assert p2["status"] == "PROMOTED"
    assert p2["new_confidence"] == "C3_LAW"

    # Verify decision recorded in database
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM decision_records WHERE id = ?;", (p2["decision_id"],))
    dec = cursor.fetchone()
    conn.close()

    assert dec is not None
    assert "Rule Promotion" in dec["title"]
