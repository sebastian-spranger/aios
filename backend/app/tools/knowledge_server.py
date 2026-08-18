import os
import uuid
import sqlite3
from typing import Dict, Any, List, Optional
from fastmcp import FastMCP
import sqlite_vec

from app.database import get_raw_connection, init_raw_sqlite
from app.services.embedding_service import get_embedding_sync

mcp = FastMCP("aios-knowledge")

VALID_CONFIDENCE_LEVELS = ["C1_CANDIDATE", "C2_VALIDATED", "C3_LAW"]


@mcp.tool()
def store_knowledge_node(
    title: str,
    category: str,
    summary: str,
    full_content: str,
    confidence_level: str = "C1_CANDIDATE",
    source_project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Stores an architectural guideline, decision, or project rule in the knowledge base.
    Indexes in both FTS5 (BM25 full-text) and sqlite-vec (dense embeddings).
    """
    if confidence_level not in VALID_CONFIDENCE_LEVELS:
        raise ValueError(f"Invalid confidence_level: {confidence_level}. Must be one of {VALID_CONFIDENCE_LEVELS}")

    init_raw_sqlite()
    node_id = f"kn_{uuid.uuid4().hex[:12]}"
    conn = get_raw_connection()
    cursor = conn.cursor()

    try:
        # 1. Insert into knowledge_nodes
        cursor.execute("""
            INSERT INTO knowledge_nodes (
                id, title, category, confidence_level, summary, full_content, source_project_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?);
        """, (node_id, title, category, confidence_level, summary, full_content, source_project_id))

        # 2. Insert into FTS5 index
        # Clean terms for FTS tokenization
        cursor.execute("""
            INSERT INTO knowledge_fts (node_id, title, summary, full_content)
            VALUES (?, ?, ?, ?);
        """, (node_id, title, summary, full_content))

        # 3. Generate embedding and insert into sqlite-vec table
        embedding = get_embedding_sync(f"{title}\n{summary}\n{full_content}")
        serialized_vec = sqlite_vec.serialize_float32(embedding)

        try:
            cursor.execute("""
                INSERT INTO vec_knowledge_nodes (node_id, embedding)
                VALUES (?, ?);
            """, (node_id, serialized_vec))
        except Exception:
            pass

        conn.commit()
    finally:
        conn.close()

    return {
        "node_id": node_id,
        "title": title,
        "category": category,
        "confidence_level": confidence_level,
        "status": "STORED",
    }


@mcp.tool()
def search_knowledge_hybrid(
    query: str,
    top_k: int = 5,
    category_filter: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Executes hybrid search (FTS5 BM25 keyword search + Dense Vector cosine similarity)
    combined via Reciprocal Rank Fusion (RRF: 1 / (60 + rank)).
    """
    init_raw_sqlite()
    conn = get_raw_connection()
    cursor = conn.cursor()

    fts_ranks: Dict[str, int] = {}
    vec_ranks: Dict[str, int] = {}

    try:
        # 1. FTS5 Search
        # Sanitize query for FTS5 (replace special characters)
        sanitized_fts_query = "".join([c if c.isalnum() or c.isspace() else " " for c in query]).strip()
        if sanitized_fts_query:
            # Build OR match query
            fts_match = " OR ".join([f'"{w}"' for w in sanitized_fts_query.split() if w])
            if fts_match:
                try:
                    cursor.execute("""
                        SELECT node_id, rank
                        FROM knowledge_fts
                        WHERE knowledge_fts MATCH ?
                        ORDER BY rank
                        LIMIT ?;
                    """, (fts_match, top_k * 3))
                    for idx, row in enumerate(cursor.fetchall()):
                        fts_ranks[row["node_id"]] = idx + 1
                except Exception:
                    pass

        # 2. Dense Vector Search via sqlite-vec
        query_embedding = get_embedding_sync(query)
        serialized_query = sqlite_vec.serialize_float32(query_embedding)

        try:
            cursor.execute("""
                SELECT node_id, distance
                FROM vec_knowledge_nodes
                WHERE embedding MATCH ?
                ORDER BY distance
                LIMIT ?;
            """, (serialized_query, top_k * 3))
            for idx, row in enumerate(cursor.fetchall()):
                vec_ranks[row["node_id"]] = idx + 1
        except Exception:
            pass

        # 3. Reciprocal Rank Fusion (RRF)
        all_node_ids = set(fts_ranks.keys()) | set(vec_ranks.keys())
        rrf_scores: Dict[str, float] = {}

        for nid in all_node_ids:
            score = 0.0
            if nid in fts_ranks:
                score += 1.0 / (60.0 + fts_ranks[nid])
            if nid in vec_ranks:
                score += 1.0 / (60.0 + vec_ranks[nid])
            rrf_scores[nid] = score

        if not rrf_scores:
            return []

        # Sort candidate IDs by RRF score descending
        sorted_nodes = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        target_ids = [nid for nid, _ in sorted_nodes]

        # Fetch metadata from knowledge_nodes
        placeholders = ",".join(["?"] * len(target_ids))
        query_sql = f"""
            SELECT id, title, category, confidence_level, summary, occurrences_count, updated_at
            FROM knowledge_nodes
            WHERE id IN ({placeholders})
        """
        params: List[Any] = list(target_ids)
        if category_filter:
            query_sql += " AND category = ?"
            params.append(category_filter)

        cursor.execute(query_sql, params)
        rows_by_id = {row["id"]: dict(row) for row in cursor.fetchall()}

        results = []
        for nid, rrf_score in sorted_nodes:
            if nid in rows_by_id:
                item = rows_by_id[nid]
                item["rrf_score"] = round(rrf_score, 5)
                results.append(item)

        return results
    finally:
        conn.close()


@mcp.tool()
def get_knowledge_node(node_id: str) -> Optional[Dict[str, Any]]:
    """Retrieves the full content and metadata of a specific knowledge node."""
    init_raw_sqlite()
    conn = get_raw_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT id, title, category, confidence_level, summary, full_content, source_project_id, occurrences_count, created_at, updated_at
            FROM knowledge_nodes
            WHERE id = ?;
        """, (node_id,))
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


@mcp.tool()
def promote_knowledge_rule(
    node_id: str,
    target_confidence: str,
    rationale: str,
    override_by_founder: bool = False,
) -> Dict[str, Any]:
    """
    Promotes a knowledge rule through confidence tiers:
    C1_CANDIDATE -> C2_VALIDATED -> C3_LAW.
    """
    if target_confidence not in VALID_CONFIDENCE_LEVELS:
        raise ValueError(f"Invalid target_confidence: {target_confidence}. Must be in {VALID_CONFIDENCE_LEVELS}")

    init_raw_sqlite()
    conn = get_raw_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT id, title, confidence_level, occurrences_count FROM knowledge_nodes WHERE id = ?;", (node_id,))
        node = cursor.fetchone()
        if not node:
            raise ValueError(f"Knowledge node '{node_id}' not found.")

        current_level = node["confidence_level"]

        # Validate transition
        if current_level == "C1_CANDIDATE" and target_confidence == "C3_LAW" and not override_by_founder:
            raise ValueError("Direct promotion from C1_CANDIDATE to C3_LAW requires founder override.")

        # Update node
        cursor.execute("""
            UPDATE knowledge_nodes
            SET confidence_level = ?, occurrences_count = occurrences_count + 1, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
        """, (target_confidence, node_id))

        # Record decision
        decision_id = f"dec_{uuid.uuid4().hex[:8]}"
        cursor.execute("""
            INSERT INTO decision_records (
                id, title, context, decision_taken, rationale, override_by_founder
            ) VALUES (?, ?, ?, ?, ?, ?);
        """, (
            decision_id,
            f"Rule Promotion: {node['title']} ({current_level} -> {target_confidence})",
            f"Evaluated rule node {node_id}",
            f"Promoted to {target_confidence}",
            rationale,
            override_by_founder
        ))

        conn.commit()

        return {
            "node_id": node_id,
            "title": node["title"],
            "previous_confidence": current_level,
            "new_confidence": target_confidence,
            "decision_id": decision_id,
            "status": "PROMOTED",
        }
    finally:
        conn.close()


@mcp.tool()
def link_knowledge_nodes(
    source_node_id: str,
    target_node_id: str,
    relation_type: str = "DEPENDS_ON",
    weight: float = 1.0,
) -> Dict[str, Any]:
    """
    Creates a directed dependency or relationship edge between two knowledge rules.
    Relation types: DEPENDS_ON, ENFORCES, SUPERSEDES, DERIVED_FROM, RELATES_TO.
    """
    from app.services.promotion_engine import PromotionEngine
    engine = PromotionEngine()
    edge_id = engine.add_edge(source_node_id, target_node_id, relation_type, weight)
    return {
        "edge_id": edge_id,
        "source_node_id": source_node_id,
        "target_node_id": target_node_id,
        "relation_type": relation_type,
        "status": "LINKED",
    }

