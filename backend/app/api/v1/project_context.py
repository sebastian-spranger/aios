"""
project_context.py
------------------
GET /api/v1/project/{name}/context

The single entry point for agents working on a specific project.
Returns CLAUDE.md content + Graphify communities + recent KB entries.
Token cost: ~500-800 tokens (vs 50,000+ for a full folder walk).
"""

from fastapi import APIRouter, HTTPException, Depends
from typing import Any, Dict, Optional
import sqlite3
from pathlib import Path

from app.auth import get_current_founder
from app.config import settings
from app.services.scanner import ProjectScanner
from app.services.graphify_bridge import GraphifyBridge

router = APIRouter(prefix="/project", tags=["project-context"])


@router.get("/{project_name}/context", response_model=None)
async def get_project_context(
    project_name: str,
    deep: bool = False,   # Set ?deep=true to include full Graphify nodes (graph.json load)
    _founder=Depends(get_current_founder),
) -> Dict[str, Any]:
    """
    Returns focused context for a single project.

    **Token-efficient by design:**
    - Reads only CLAUDE.md (~500 tokens) not the full project folder
    - Graphify summary from labels.json (12 KB) unless ?deep=true
    - Knowledge Base: last 5 relevant entries from SQLite (deterministic, fast)

    ?deep=true: also loads graph.json nodes for this project (~30 nodes)
    """
    scanner = ProjectScanner(settings.WORKSPACE_ROOT)
    graphify = GraphifyBridge()

    # 1. Project metadata from CLAUDE.md (token-efficient)
    context = scanner.get_project_context(project_name)
    if "error" in context:
        raise HTTPException(status_code=404, detail=context["error"])

    # 2. Graphify communities (labels only — 12 KB file, not 6 MB graph.json)
    graphify_summary = graphify.get_project_summary(project_name)
    context["graphify"] = graphify_summary

    # 3. Deep mode: include actual graph nodes
    if deep:
        context["graphify"]["nodes"] = graphify.get_nodes_for_project(project_name)

    # 4. Recent Knowledge Base entries related to this project
    context["knowledge_entries"] = _get_recent_knowledge(project_name)

    # 5. Token cost estimate (informational)
    claude_md_len = len(context.get("claude_md_content") or "")
    context["_meta"] = {
        "token_source": "CLAUDE.md + Graphify labels + KB",
        "claude_md_chars": claude_md_len,
        "estimated_tokens": (claude_md_len // 4) + 200,
        "deep_mode": deep,
    }

    return context


def _get_recent_knowledge(project_name: str, limit: int = 5) -> list:
    """Fetch the most recent knowledge entries related to this project from SQLite."""
    try:
        db_path = settings.DB_PATH
        if not Path(db_path).exists():
            return []
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        # FTS5 search if available, otherwise LIKE fallback
        try:
            cursor.execute("""
                SELECT kn.id, kn.title, kn.summary, kn.confidence_level, kn.updated_at
                FROM knowledge_fts fts
                JOIN knowledge_nodes kn ON kn.id = fts.node_id
                WHERE knowledge_fts MATCH ?
                ORDER BY kn.updated_at DESC
                LIMIT ?
            """, (project_name, limit))
        except Exception:
            cursor.execute("""
                SELECT id, title, summary, confidence_level, updated_at
                FROM knowledge_nodes
                WHERE title LIKE ? OR summary LIKE ?
                ORDER BY updated_at DESC
                LIMIT ?
            """, (f"%{project_name}%", f"%{project_name}%", limit))

        rows = cursor.fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except Exception:
        return []
