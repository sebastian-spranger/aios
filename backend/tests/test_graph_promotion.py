import pytest
from pathlib import Path
from app.database import init_raw_sqlite, get_raw_connection
from app.tools.knowledge_server import store_knowledge_node
from app.services.promotion_engine import PromotionEngine
from app.services.graph_visualizer import GraphVisualizer


@pytest.fixture(autouse=True)
def clean_graph_db():
    init_raw_sqlite()
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM knowledge_edges;")
    cursor.execute("DELETE FROM knowledge_nodes;")
    cursor.execute("DELETE FROM knowledge_fts;")
    try:
        cursor.execute("DELETE FROM vec_knowledge_nodes;")
    except Exception:
        pass
    conn.commit()
    conn.close()


def test_edge_creation_and_graph_build():
    n1 = store_knowledge_node("Token Budget Rule", "TOKEN", "Zero cost", "Content 1", "C3_LAW")
    n2 = store_knowledge_node("Deterministic Router", "ROUTING", "Router logic", "Content 2", "C2_VALIDATED")

    engine = PromotionEngine()
    edge_id = engine.add_edge(n2["node_id"], n1["node_id"], relation_type="DEPENDS_ON")
    assert edge_id.startswith("edge_")

    G = engine.build_networkx_graph()
    assert len(G.nodes) == 2
    assert len(G.edges) == 1
    assert G.has_edge(n2["node_id"], n1["node_id"])


def test_cycle_detection():
    n1 = store_knowledge_node("Rule A", "CAT", "Summary A", "Content A", "C1_CANDIDATE")
    n2 = store_knowledge_node("Rule B", "CAT", "Summary B", "Content B", "C1_CANDIDATE")
    n3 = store_knowledge_node("Rule C", "CAT", "Summary C", "Content C", "C1_CANDIDATE")

    engine = PromotionEngine()
    engine.add_edge(n1["node_id"], n2["node_id"], "DEPENDS_ON")
    engine.add_edge(n2["node_id"], n3["node_id"], "DEPENDS_ON")
    engine.add_edge(n3["node_id"], n1["node_id"], "DEPENDS_ON")

    cycles = engine.detect_cycles()
    assert len(cycles) >= 1
    assert len(cycles[0]) == 3


def test_centrality_and_hub_detection():
    hub = store_knowledge_node("Core Architecture Law", "ARCH", "Central Hub", "Content", "C3_LAW")
    l1 = store_knowledge_node("Leaf 1", "ARCH", "Leaf", "Content", "C1_CANDIDATE")
    l2 = store_knowledge_node("Leaf 2", "ARCH", "Leaf", "Content", "C1_CANDIDATE")
    l3 = store_knowledge_node("Leaf 3", "ARCH", "Leaf", "Content", "C1_CANDIDATE")

    engine = PromotionEngine()
    engine.add_edge(l1["node_id"], hub["node_id"], "DEPENDS_ON")
    engine.add_edge(l2["node_id"], hub["node_id"], "DEPENDS_ON")
    engine.add_edge(l3["node_id"], hub["node_id"], "DEPENDS_ON")

    centrality = engine.calculate_centrality()
    assert hub["node_id"] in centrality
    assert centrality[hub["node_id"]]["is_hub_node"] is True
    assert centrality[hub["node_id"]]["in_degree"] == 3


def test_autonomous_promotion_evaluation_and_execution():
    n1 = store_knowledge_node("Candidate Rule", "OPT", "Candidate", "Content", "C1_CANDIDATE")
    
    # Bump occurrences to 5 directly in database
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE knowledge_nodes SET occurrences_count = 5 WHERE id = ?;", (n1["node_id"],))
    conn.commit()
    conn.close()

    engine = PromotionEngine()
    candidates = engine.evaluate_and_promote(auto_execute=True, min_c2_occurrences=3)

    assert len(candidates) == 1
    assert candidates[0]["target_confidence"] == "C2_VALIDATED"
    assert candidates[0]["status"] == "PROMOTED"

    # Verify updated level in DB
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT confidence_level FROM knowledge_nodes WHERE id = ?;", (n1["node_id"],))
    row = cursor.fetchone()
    conn.close()
    assert row["confidence_level"] == "C2_VALIDATED"


def test_mermaid_and_html_generation(tmp_path):
    n1 = store_knowledge_node("Law 1", "CAT", "Summary 1", "Content 1", "C3_LAW")
    n2 = store_knowledge_node("Candidate 2", "CAT", "Summary 2", "Content 2", "C1_CANDIDATE")

    engine = PromotionEngine()
    engine.add_edge(n2["node_id"], n1["node_id"], "DEPENDS_ON")

    viz = GraphVisualizer()
    mermaid_str = viz.generate_mermaid()
    assert "graph TD;" in mermaid_str
    assert "c3" in mermaid_str
    assert "DEPENDS_ON" in mermaid_str

    html_file = str(tmp_path / "test_topology.html")
    exported_path = viz.export_interactive_html(html_file)
    assert Path(exported_path).exists()
    content = Path(exported_path).read_text(encoding="utf-8")
    assert "AIOS Knowledge Topology" in content
