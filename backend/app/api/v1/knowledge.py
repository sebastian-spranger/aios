import sqlite3
from typing import List, Optional
from fastapi import APIRouter, Query, HTTPException
from app.config import settings
from app.schemas.knowledge import KnowledgeNodeSchema, KnowledgeSearchResponse, RulePromotionRequest
from app.services.hybrid_search import HybridSearchService

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

def get_db_connection():
    conn = sqlite3.connect(settings.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@router.get("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    q: str = Query("", description="Keywords or search query"),
    category: Optional[str] = Query(None, description="Filter by category"),
    min_confidence: Optional[str] = Query(None, description="C1_CANDIDATE, C2_VALIDATED, C3_LAW"),
    limit: int = Query(25, ge=1, le=100)
):
    """Searches the unified knowledge base across all projects and Graphify clusters."""
    search_service = HybridSearchService()
    results = search_service.search_knowledge(
        query=q,
        category=category,
        min_confidence=min_confidence,
        limit=limit
    )
    return KnowledgeSearchResponse(
        query=q,
        total_results=len(results),
        results=results
    )

@router.get("/rules", response_model=List[KnowledgeNodeSchema])
async def get_active_rules(confidence: Optional[str] = Query(None)):
    """Fetches codified organizational rules (C1, C2, C3)."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    sql = "SELECT * FROM knowledge_nodes WHERE category IN ('LLM_RULE', 'ARCHITECTURE', 'SCRAPING')"
    params = []
    if confidence:
        sql += " AND confidence_level = ?"
        params.append(confidence)
    sql += " ORDER BY confidence_level DESC, occurrences_count DESC"

    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.post("/promote")
async def promote_rule(payload: RulePromotionRequest):
    """Promotes a knowledge node along the C1 -> C2 -> C3 confidence ladder."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE knowledge_nodes 
        SET confidence_level = ?, occurrences_count = occurrences_count + 1, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (payload.target_confidence, payload.node_id))
    
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Knowledge node not found")
    
    conn.commit()
    conn.close()
    return {"status": "success", "node_id": payload.node_id, "new_confidence": payload.target_confidence}
