import uuid
import sqlite3
from typing import Dict, Any, List, Optional, Tuple
import networkx as nx

from app.database import get_raw_connection, init_raw_sqlite
from app.tools.knowledge_server import promote_knowledge_rule

VALID_RELATIONS = ["DEPENDS_ON", "ENFORCES", "SUPERSEDES", "DERIVED_FROM", "RELATES_TO"]


class PromotionEngine:
    """
    Autonomous Knowledge Graph & Promotion Engine (AIOS-T12).
    Manages C1 -> C2 -> C3 confidence promotions, rule relationships, centrality, and cycle detection.
    """

    def __init__(self):
        init_raw_sqlite()

    def add_edge(
        self,
        source_node_id: str,
        target_node_id: str,
        relation_type: str = "DEPENDS_ON",
        weight: float = 1.0,
    ) -> str:
        """Creates a directed relationship between two knowledge nodes."""
        if relation_type not in VALID_RELATIONS:
            raise ValueError(f"Invalid relation_type: {relation_type}. Must be in {VALID_RELATIONS}")

        conn = get_raw_connection()
        cursor = conn.cursor()
        edge_id = f"edge_{uuid.uuid4().hex[:10]}"

        try:
            # Check source and target existence
            cursor.execute("SELECT id FROM knowledge_nodes WHERE id IN (?, ?);", (source_node_id, target_node_id))
            found_ids = {row["id"] for row in cursor.fetchall()}
            if source_node_id not in found_ids or target_node_id not in found_ids:
                raise ValueError(f"Both nodes must exist in knowledge_nodes. Found: {found_ids}")

            cursor.execute("""
                INSERT INTO knowledge_edges (id, source_node_id, target_node_id, relation_type, weight)
                VALUES (?, ?, ?, ?, ?);
            """, (edge_id, source_node_id, target_node_id, relation_type, weight))
            conn.commit()
            return edge_id
        finally:
            conn.close()

    def build_networkx_graph(self) -> nx.DiGraph:
        """Constructs an in-memory NetworkX directed graph from SQLite nodes & edges."""
        G = nx.DiGraph()
        conn = get_raw_connection()
        cursor = conn.cursor()

        try:
            # Load Nodes
            cursor.execute("""
                SELECT id, title, category, confidence_level, occurrences_count
                FROM knowledge_nodes;
            """)
            for row in cursor.fetchall():
                G.add_node(
                    row["id"],
                    title=row["title"],
                    category=row["category"],
                    confidence_level=row["confidence_level"],
                    occurrences=row["occurrences_count"],
                )

            # Load Edges
            cursor.execute("""
                SELECT id, source_node_id, target_node_id, relation_type, weight
                FROM knowledge_edges;
            """)
            for row in cursor.fetchall():
                G.add_edge(
                    row["source_node_id"],
                    row["target_node_id"],
                    id=row["id"],
                    relation=row["relation_type"],
                    weight=row["weight"],
                )

            return G
        finally:
            conn.close()

    def detect_cycles(self) -> List[List[str]]:
        """Detects circular dependency cycles in rule dependencies."""
        G = self.build_networkx_graph()
        return list(nx.simple_cycles(G))

    def calculate_centrality(self) -> Dict[str, Dict[str, Any]]:
        """
        Calculates degree centrality and identifies God Rules / Hub Nodes.
        """
        G = self.build_networkx_graph()
        if len(G) == 0:
            return {}

        degree_cent = nx.degree_centrality(G)
        in_degrees = dict(G.in_degree())
        out_degrees = dict(G.out_degree())

        results = {}
        for node_id in G.nodes:
            node_data = G.nodes[node_id]
            results[node_id] = {
                "title": node_data.get("title", ""),
                "confidence_level": node_data.get("confidence_level", "C1_CANDIDATE"),
                "degree_centrality": round(degree_cent.get(node_id, 0.0), 4),
                "in_degree": in_degrees.get(node_id, 0),
                "out_degree": out_degrees.get(node_id, 0),
                "is_hub_node": degree_cent.get(node_id, 0.0) >= 0.3 or in_degrees.get(node_id, 0) >= 3,
            }

        return results

    def evaluate_and_promote(
        self,
        auto_execute: bool = False,
        min_c2_occurrences: int = 3,
        min_c3_occurrences: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Evaluates all rules for promotion:
        - C1_CANDIDATE -> C2_VALIDATED if occurrences >= min_c2_occurrences
        - C2_VALIDATED -> C3_LAW if occurrences >= min_c3_occurrences
        """
        conn = get_raw_connection()
        cursor = conn.cursor()
        candidates: List[Dict[str, Any]] = []

        try:
            cursor.execute("""
                SELECT id, title, category, confidence_level, occurrences_count
                FROM knowledge_nodes;
            """)
            nodes = cursor.fetchall()

            for n in nodes:
                nid = n["id"]
                current_level = n["confidence_level"]
                occurrences = n["occurrences_count"]

                target_level = None
                rationale = ""

                if current_level == "C1_CANDIDATE" and occurrences >= min_c2_occurrences:
                    target_level = "C2_VALIDATED"
                    rationale = f"Verified across {occurrences} project workflows (Threshold: {min_c2_occurrences})."
                elif current_level == "C2_VALIDATED" and occurrences >= min_c3_occurrences:
                    target_level = "C3_LAW"
                    rationale = f"Established standard verified over {occurrences} production runs."

                if target_level:
                    item = {
                        "node_id": nid,
                        "title": n["title"],
                        "current_confidence": current_level,
                        "target_confidence": target_level,
                        "occurrences": occurrences,
                        "rationale": rationale,
                        "status": "PROPOSED",
                    }

                    if auto_execute:
                        promoted = promote_knowledge_rule(
                            node_id=nid,
                            target_confidence=target_level,
                            rationale=rationale,
                            override_by_founder=False,
                        )
                        item["status"] = "PROMOTED"
                        item["decision_id"] = promoted.get("decision_id")

                    candidates.append(item)

            return candidates
        finally:
            conn.close()
