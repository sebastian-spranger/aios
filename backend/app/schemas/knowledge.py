from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel

class KnowledgeNodeSchema(BaseModel):
    id: str
    title: str
    category: str  # ARCHITECTURE, LLM_RULE, MARKET_INSIGHT, ERROR_FIX, SCRAPING, GRAPHIFY_COMMUNITY
    confidence_level: str  # C1_CANDIDATE, C2_VALIDATED, C3_LAW
    summary: str
    full_content: str
    source_project_id: Optional[str] = None
    graphify_node_id: Optional[str] = None
    occurrences_count: int = 1
    created_at: Optional[datetime] = None

class KnowledgeSearchResponse(BaseModel):
    query: str
    total_results: int
    results: List[KnowledgeNodeSchema]

class RulePromotionRequest(BaseModel):
    node_id: str
    target_confidence: str  # C2_VALIDATED, C3_LAW
    validation_notes: Optional[str] = None
