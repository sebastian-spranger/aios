import sqlite3
from typing import List, Dict, Any, Optional
from app.config import settings

class HybridSearchService:
    def __init__(self, db_path: str = None):
        self.db_path = db_path or settings.DB_PATH

    def search_knowledge(
        self,
        query: str,
        category: Optional[str] = None,
        min_confidence: Optional[str] = None,
        limit: int = 25
    ) -> List[Dict[str, Any]]:
        """Searches knowledge nodes using FTS5 prioritized by confidence level (C3 > C2 > C1)."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        results = []
        cleaned_query = query.strip().replace('"', '""')

        # 1. Try FTS5 search
        if cleaned_query:
            try:
                terms = [f'"{term}"*' for term in cleaned_query.split() if len(term) > 1]
                fts_expr = " AND ".join(terms) if terms else f'"{cleaned_query}"'
                
                cursor.execute("""
                    SELECT k.id, k.title, k.category, k.confidence_level, k.summary, 
                           k.full_content, k.source_project_id, k.graphify_node_id, 
                           k.occurrences_count, k.created_at
                    FROM knowledge_fts f
                    JOIN knowledge_nodes k ON f.node_id = k.id
                    WHERE knowledge_fts MATCH ?
                    ORDER BY 
                        CASE k.confidence_level 
                            WHEN 'C3_LAW' THEN 1 
                            WHEN 'C2_VALIDATED' THEN 2 
                            ELSE 3 
                        END ASC,
                        rank ASC
                    LIMIT ?
                """, (fts_expr, limit))
                results = [dict(row) for row in cursor.fetchall()]
            except Exception:
                pass  # Fall back to standard SQL LIKE query below

        # 2. Fallback to SQL LIKE if FTS yielded 0 or failed
        if not results:
            sql = """
                SELECT id, title, category, confidence_level, summary, 
                       full_content, source_project_id, graphify_node_id, 
                       occurrences_count, created_at
                FROM knowledge_nodes
                WHERE (title LIKE ? OR summary LIKE ? OR full_content LIKE ?)
            """
            params = [f"%{cleaned_query}%", f"%{cleaned_query}%", f"%{cleaned_query}%"]

            if category:
                sql += " AND category = ?"
                params.append(category)
            if min_confidence:
                sql += " AND confidence_level = ?"
                params.append(min_confidence)

            sql += """
                ORDER BY 
                    CASE confidence_level 
                        WHEN 'C3_LAW' THEN 1 
                        WHEN 'C2_VALIDATED' THEN 2 
                        ELSE 3 
                    END ASC,
                    occurrences_count DESC 
                LIMIT ?
            """
            params.append(limit)

            cursor.execute(sql, params)
            results = [dict(row) for row in cursor.fetchall()]

        # Apply category and confidence filters if FTS was used
        if category:
            results = [r for r in results if r.get("category") == category]
        if min_confidence:
            results = [r for r in results if r.get("confidence_level") == min_confidence]

        conn.close()
        return results[:limit]
