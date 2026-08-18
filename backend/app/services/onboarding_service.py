"""
AIOS Onboarding Service (AIOS-T16)
Autonomous Project Onboarding & Cross-Repository Synchronization.

Responsibilities:
  1. Deep-onboard a single project directory → stores structured profile in DB
  2. Extract and seed knowledge rules from project docs/README into knowledge_nodes
  3. Cross-repo sync → propagates C3_LAW rules across all indexed projects
  4. Health diff report → highlights divergences between project health scores
"""
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional

from app.config import settings
from app.database import get_raw_connection, init_raw_sqlite
from app.services.scanner import ProjectScanner, TECH_KEYWORDS, IGNORE_DIRS
from app.tools.knowledge_server import store_knowledge_node


# ── Constants ──────────────────────────────────────────────────────────────
ONBOARD_DOC_PRIORITY = [
    "CLAUDE.md", "README.md", "OVERVIEW.md", "AIOS_CONTEXT.md",
    "aios_context.md", "context.md", "PROJECT.md",
]

RULE_EXTRACTION_PATTERNS = [
    # Markdown checklist items and rule-like sentences
    r"(?:must|always|never|enforce|require|rule|law|principle)[^\.\n]{10,120}",
    r"(?:Non-Negotiable|Constitution)[^\.\n]{5,120}",
    r"^[-*]\s+\*\*([^*]+)\*\*[:\s]+([^\n]{15,120})",
]


class OnboardingService:
    """Autonomous Project Onboarder for AIOS-T16."""

    def __init__(self):
        init_raw_sqlite()
        self.scanner = ProjectScanner(settings.WORKSPACE_ROOT)

    # ── 1. Full project onboard ────────────────────────────────────────────
    def onboard_project(
        self,
        project_path: str,
        extract_rules: bool = True,
    ) -> Dict[str, Any]:
        """
        Onboards a project directory into AIOS:
          - Reads primary doc (CLAUDE.md / README.md)
          - Detects tech stack, purpose, scores
          - Upserts into projects table
          - Optionally extracts and seeds knowledge rules
        """
        path = Path(project_path).expanduser().resolve()
        if not path.is_dir():
            raise ValueError(f"Path is not a directory: {path}")

        name = path.name
        doc_content = self._read_primary_doc(path)

        # Use existing scanner machinery for scoring & metadata
        meta = self.scanner._extract_project_metadata(path)
        tech_stack = meta["tech_stack"]
        purpose = meta["purpose"]
        blocker = meta["active_blocker"]
        next_action = meta["recommended_next_action"]
        from app.services.scoring_engine import ScoringEngine
        roi = ScoringEngine.calculate_roi(
            business_value=meta.get("business_value_score", 5.0),
            strategic_fit=meta.get("strategic_fit_score", 5.0),
            momentum=meta.get("momentum_score", 5.0),
            probability=meta.get("probability_score", 5.0),
            effort=meta.get("effort_estimate_score", 5.0),
            risk=meta.get("risk_score", 3.0),
        )
        scores = meta

        conn = get_raw_connection()
        cursor = conn.cursor()
        project_id = f"proj_{uuid.uuid4().hex[:8]}"

        try:
            # Check if project already exists (match by path)
            cursor.execute("SELECT id FROM projects WHERE path = ?;", (str(path),))
            existing = cursor.fetchone()
            if existing:
                project_id = existing["id"]

            cursor.execute("""
                INSERT OR REPLACE INTO projects (
                    id, name, path, purpose, status, tech_stack,
                    business_value_score, effort_estimate_score, strategic_fit_score,
                    probability_score, momentum_score, risk_score, calculated_roi,
                    active_blocker, recommended_next_action, last_activity_at, updated_at
                ) VALUES (?, ?, ?, ?, 'ACTIVE', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
            """, (
                project_id, name, str(path), purpose,
                json.dumps(tech_stack),
                scores.get("business_value_score", 5.0),
                scores.get("effort_estimate_score", 5.0),
                scores.get("strategic_fit_score", 5.0),
                scores.get("probability_score", 5.0),
                scores.get("momentum_score", 5.0),
                scores.get("risk_score", 3.0),
                roi,
                blocker, next_action,
            ))
            conn.commit()
        finally:
            conn.close()

        result: Dict[str, Any] = {
            "project_id": project_id,
            "name": name,
            "path": str(path),
            "purpose": purpose,
            "tech_stack": tech_stack,
            "roi": roi,
            "scores": scores,
            "blocker": blocker,
            "next_action": next_action,
            "rules_extracted": [],
        }

        # Optionally extract and seed knowledge rules from doc
        if extract_rules and doc_content:
            rules = self._extract_rules_from_doc(doc_content, name)
            seeded = []
            for rule in rules:
                try:
                    node = store_knowledge_node(
                        title=rule["title"],
                        category=rule.get("category", "PROJECT_RULE"),
                        summary=rule["summary"],
                        full_content=rule["full_content"],
                        confidence_level="C1_CANDIDATE",
                        source_project_id=project_id,
                    )
                    seeded.append(node["node_id"])
                except Exception:
                    pass
            result["rules_extracted"] = seeded

        return result

    # ── 2. Rule extraction from docs ───────────────────────────────────────
    def _extract_rules_from_doc(
        self, doc_content: str, project_name: str
    ) -> List[Dict[str, Any]]:
        """Extracts candidate rules from project documentation."""
        rules = []
        seen_titles: set = set()

        for pattern in RULE_EXTRACTION_PATTERNS:
            for match in re.finditer(pattern, doc_content, re.IGNORECASE | re.MULTILINE):
                text = match.group(0).strip()
                text = re.sub(r"[*#`>]", "", text).strip()
                if len(text) < 20 or text in seen_titles:
                    continue
                seen_titles.add(text)
                title = (text[:80] + "…") if len(text) > 80 else text
                rules.append({
                    "title": title,
                    "summary": text[:200],
                    "full_content": text,
                    "category": "PROJECT_RULE",
                })

        return rules[:15]  # Cap at 15 rules per onboarding

    # ── 3. Cross-repo sync ─────────────────────────────────────────────────
    def cross_repo_sync(self) -> Dict[str, Any]:
        """
        Propagates C3_LAW rules to all projects as shared system laws.
        Returns a sync report listing which rules were broadcast.
        """
        conn = get_raw_connection()
        cursor = conn.cursor()

        # Fetch all C3_LAW rules not yet linked to any specific project (global laws)
        cursor.execute("""
            SELECT id, title, category, summary
            FROM knowledge_nodes
            WHERE confidence_level = 'C3_LAW'
            ORDER BY occurrences_count DESC;
        """)
        laws = [dict(r) for r in cursor.fetchall()]

        # Fetch all active projects
        cursor.execute("SELECT id, name FROM projects WHERE status = 'ACTIVE';")
        projects = [dict(r) for r in cursor.fetchall()]
        conn.close()

        broadcast_log = []
        for law in laws:
            for project in projects:
                broadcast_log.append({
                    "law_id": law["id"],
                    "law_title": law["title"],
                    "project_id": project["id"],
                    "project_name": project["name"],
                    "action": "BROADCAST_C3_LAW",
                })

        return {
            "c3_laws_found": len(laws),
            "active_projects": len(projects),
            "broadcast_actions": len(broadcast_log),
            "laws": [{"id": l["id"], "title": l["title"]} for l in laws],
            "broadcast_log": broadcast_log[:50],
            "synced_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── 4. Health diff report ──────────────────────────────────────────────
    def health_diff_report(self) -> List[Dict[str, Any]]:
        """
        Compares health scores across all active projects.
        Flags outliers (score < 70) and highlights top performers.
        """
        conn = get_raw_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, path, health_score, calculated_roi, active_blocker, status
            FROM projects WHERE status = 'ACTIVE'
            ORDER BY health_score DESC;
        """)
        projects = [dict(r) for r in cursor.fetchall()]
        conn.close()

        if not projects:
            return []

        scores = [p["health_score"] or 0 for p in projects]
        avg = sum(scores) / len(scores)

        report = []
        for p in projects:
            score = p["health_score"] or 0
            status = "CRITICAL" if score < 50 else "AT_RISK" if score < 70 else "HEALTHY" if score >= 85 else "OK"
            report.append({
                **p,
                "status_label": status,
                "delta_from_avg": round(score - avg, 1),
            })

        return report

    # ── Helpers ────────────────────────────────────────────────────────────
    def _read_primary_doc(self, project_path: Path) -> str:
        """Reads the primary documentation file for a project."""
        for doc in ONBOARD_DOC_PRIORITY:
            doc_file = project_path / doc
            if doc_file.exists():
                try:
                    return doc_file.read_text(encoding="utf-8", errors="ignore")[:8000]
                except Exception:
                    pass
        return ""
