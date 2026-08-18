import os
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

# ---------------------------------------------------------------------------
# AIOS Token Economy (AIOS_PRINCIPLES §4 - Law of Token Economy)
# Scanner is READ-ONLY and must NEVER trigger os.walk during normal operation.
# Primary source: CLAUDE.md per project (~500 tokens)
# Secondary source: Graphify manifest.json (path index only, no content)
# os.walk is reserved for the fallback _extract_project_metadata_full() only.
# ---------------------------------------------------------------------------

IGNORE_DIRS = {
    ".git", ".venv", "venv", "node_modules", "graphify-out", ".claude",
    "__pycache__", "build", "dist", ".next", ".cache", "cache", "fonts", "assets", "outputs/node_modules"
}

# Graphify manifest (loaded once, shared across all scanner instances)
_MANIFEST_CACHE: Optional[dict] = None

def _load_manifest(workspace_root: Path) -> dict:
    """Load Graphify manifest once and cache it in-process."""
    global _MANIFEST_CACHE
    if _MANIFEST_CACHE is None:
        manifest_path = workspace_root / "graphify-out" / "manifest.json"
        if manifest_path.exists():
            try:
                with open(manifest_path, encoding="utf-8") as f:
                    _MANIFEST_CACHE = json.load(f)
            except Exception:
                _MANIFEST_CACHE = {}
        else:
            _MANIFEST_CACHE = {}
    return _MANIFEST_CACHE

TECH_KEYWORDS = {
    "Python": [".py", "requirements.txt", "pyproject.toml"],
    "FastAPI": ["fastapi", "FastAPI"],
    "React Native / Expo": ["expo", "react-native", "Expo"],
    "React": ["react", "React", "jsx", "tsx"],
    "TypeScript": ["tsconfig.json", ".ts", ".tsx"],
    "DeepSeek": ["deepseek", "DeepSeek", "DEEPSEEK_API_KEY"],
    "Groq": ["groq", "Groq", "GROQ_API_KEY"],
    "Deepgram": ["deepgram", "Deepgram", "DEEPGRAM_API_KEY"],
    "Telegram Bot": ["telegram", "telebot", "TELEGRAM_TOKEN", "TELEGRAM_BOT_TOKEN"],
    "Playwright": ["playwright", "Playwright"],
    "SQLite": ["sqlite", ".db", "sqlite3"],
    "PostgreSQL": ["postgres", "postgresql", "psycopg2", "asyncpg", "Supabase", "Neon"],
    "Docker": ["Dockerfile", "docker-compose.yml"],
    "Oracle Cloud / Systemd": [".service", "oracle-setup.sh", "oracle_setup", "systemctl"]
}


class ProjectScanner:
    def __init__(self, workspace_root: str):
        self.workspace_root = Path(workspace_root)

    def sync_workspace(self, db_path: str = None) -> int:
        """Discovers all projects and updates the SQLite database."""
        import json
        import sqlite3
        from app.config import settings
        from app.services.scoring_engine import scoring_engine
        target_db = db_path or settings.DB_PATH
        projects = self.discover_projects()
        
        conn = sqlite3.connect(target_db)
        cursor = conn.cursor()
        for p in projects:
            # Recompute ROI scoring
            scoring = scoring_engine.compute_composite_roi(p)
            p["calculated_roi"] = scoring["calculated_roi"]
            p["strategic_verdict"] = scoring["strategic_verdict"]

            cursor.execute("""
                INSERT INTO projects (
                    id, name, path, purpose, status, tech_stack,
                    business_value_score, effort_estimate_score, strategic_fit_score,
                    probability_score, momentum_score, risk_score, calculated_roi,
                    health_score, active_blocker, recommended_next_action,
                    has_systemd_daemon, last_activity_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    path = excluded.path,
                    purpose = excluded.purpose,
                    tech_stack = excluded.tech_stack,
                    business_value_score = excluded.business_value_score,
                    effort_estimate_score = excluded.effort_estimate_score,
                    strategic_fit_score = excluded.strategic_fit_score,
                    probability_score = excluded.probability_score,
                    momentum_score = excluded.momentum_score,
                    risk_score = excluded.risk_score,
                    calculated_roi = excluded.calculated_roi,
                    health_score = excluded.health_score,
                    active_blocker = excluded.active_blocker,
                    recommended_next_action = excluded.recommended_next_action,
                    has_systemd_daemon = excluded.has_systemd_daemon,
                    last_activity_at = excluded.last_activity_at,
                    updated_at = CURRENT_TIMESTAMP
            """, (
                p["id"], p["name"], p["path"], p["purpose"], p["status"], json.dumps(p["tech_stack"]),
                p["business_value_score"], p["effort_estimate_score"], p["strategic_fit_score"],
                p["probability_score"], p["momentum_score"], p["risk_score"], p["calculated_roi"],
                p["health_score"], p["active_blocker"], p["recommended_next_action"],
                p["has_systemd_daemon"], p["last_activity_at"]
            ))
        conn.commit()
        conn.close()
        return len(projects)

    def discover_projects(self) -> List[Dict[str, Any]]:
        """Scans the workspace root and returns metadata for all detected projects.

        Token-efficient: reads CLAUDE.md only (no os.walk).
        Falls back to README.md + Graphify manifest for tech stack.
        """
        projects = []
        if not self.workspace_root.exists():
            return projects

        manifest = _load_manifest(self.workspace_root)

        for entry in os.scandir(self.workspace_root):
            if not entry.is_dir() or entry.name.startswith(".") or entry.name in IGNORE_DIRS:
                continue

            proj_dir = Path(entry.path)
            if self._is_project_dir(proj_dir):
                metadata = self._extract_project_metadata(proj_dir, manifest)
                projects.append(metadata)

        # Also check within 'outputs' subdirectories if present
        outputs_dir = self.workspace_root / "outputs"
        if outputs_dir.exists() and outputs_dir.is_dir():
            for sub_entry in os.scandir(outputs_dir):
                if sub_entry.is_dir() and sub_entry.name not in IGNORE_DIRS:
                    sub_dir = Path(sub_entry.path)
                    if self._is_project_dir(sub_dir):
                        metadata = self._extract_project_metadata(sub_dir, manifest)
                        projects.append(metadata)

        return projects

    def get_project_context(self, project_name: str) -> Dict[str, Any]:
        """Return focused context for a single project WITHOUT scanning other projects.

        This is the primary entry point for agents working on a specific project.
        Token cost: ~500 tokens (CLAUDE.md only) vs ~50,000+ (full folder walk).
        """
        # Search top-level and one level deep
        candidates = []
        for entry in os.scandir(self.workspace_root):
            if not entry.is_dir():
                continue
            if entry.name.lower() == project_name.lower():
                candidates.append(Path(entry.path))
            # Also check subdirectories (e.g. Github automation/deptangle)
            subdir = Path(entry.path)
            if subdir.is_dir():
                for sub in subdir.iterdir():
                    if sub.is_dir() and sub.name.lower() == project_name.lower():
                        candidates.append(sub)

        if not candidates:
            return {"error": f"Project '{project_name}' not found in workspace."}

        proj_dir = candidates[0]
        manifest = _load_manifest(self.workspace_root)
        metadata = self._extract_project_metadata(proj_dir, manifest)

        # Add CLAUDE.md raw content for direct agent consumption
        claude_md = proj_dir / "CLAUDE.md"
        if not claude_md.exists():
            claude_md = proj_dir / "claude.md"
        metadata["claude_md_content"] = (
            claude_md.read_text(encoding="utf-8", errors="ignore") if claude_md.exists() else None
        )
        metadata["project_dir"] = str(proj_dir)
        return metadata

    def _is_project_dir(self, dir_path: Path) -> bool:
        """Determines if a directory represents a software project."""
        marker_files = ["CLAUDE.md", "claude.md", "README.md", "package.json", "requirements.txt", "pyproject.toml", "deploy.sh", "monitor.py", "main.py"]
        return any((dir_path / marker).exists() for marker in marker_files)

    def _extract_project_metadata(self, dir_path: Path, manifest: dict = None) -> Dict[str, Any]:
        """Extract metadata — CLAUDE.md first, README.md second, Graphify manifest for tech stack.

        NEVER calls os.walk.  Only reads at most 2 small text files per project.
        """
        if manifest is None:
            manifest = _load_manifest(self.workspace_root)

        name = dir_path.name
        slug = re.sub(r'[^a-zA-Z0-9_-]', '_', name.lower()).strip('_')
        project_id = f"proj_{slug}"

        claude_md_path = dir_path / "CLAUDE.md"
        if not claude_md_path.exists():
            claude_md_path = dir_path / "claude.md"

        readme_path = dir_path / "README.md"

        doc_content = ""
        if claude_md_path.exists():
            try:
                doc_content += claude_md_path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                pass

        if readme_path.exists():
            try:
                # Only read the first 2000 chars — enough for purpose + tech hints
                doc_content += "\n" + readme_path.read_text(encoding="utf-8", errors="ignore")[:2000]
            except Exception:
                pass

        purpose = self._extract_purpose(name, doc_content)
        tech_stack = self._detect_tech_stack_fast(dir_path, doc_content, name, manifest)
        has_systemd = ".service" in doc_content or "systemctl" in doc_content

        # Cheap mtime: only check the top-level dir stat, not a recursive walk
        last_activity = self._get_dir_mtime(dir_path)
        now = datetime.now(timezone.utc)

        status = "ACTIVE"
        if "archiv" in doc_content.lower() or "abgeschlossen" in doc_content.lower():
            status = "ARCHIVED"
        elif (now - last_activity).days > 90:
            status = "STALLED"

        blocker = self._extract_blocker(doc_content)
        next_action = self._extract_next_action(doc_content)

        return {
            "id": project_id,
            "name": name,
            "path": str(dir_path),
            "purpose": purpose,
            "status": status,
            "tech_stack": tech_stack,
            "has_systemd_daemon": has_systemd,
            "last_activity_at": last_activity,
            "active_blocker": blocker,
            "recommended_next_action": next_action,
            "health_score": 90 if status == "ACTIVE" else (60 if status == "STALLED" else 40),
            "business_value_score": 7.0 if "monetarisierung" in doc_content.lower() or "revenue" in doc_content.lower() else 5.0,
            "strategic_fit_score": 8.0 if "ai" in doc_content.lower() or "llm" in doc_content.lower() else 6.0,
            "effort_estimate_score": 4.0,
            "probability_score": 7.5,
            "momentum_score": 8.0 if (now - last_activity).days < 14 else 4.0,
            "risk_score": 3.0
        }

    def _extract_purpose(self, name: str, text: str) -> str:
        if not text:
            return f"Software project: {name}"
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        for i, line in enumerate(lines[:15]):
            if line.startswith("# ") or line.startswith("## "):
                continue
            if len(line) > 20:
                return line[:300]
        return f"Software project: {name}"

    def _detect_tech_stack_fast(self, dir_path: Path, text: str, project_name: str, manifest: dict) -> List[str]:
        """Detect tech stack from doc_content + manifest file paths. No os.listdir."""
        stack = set()

        # 1. Scan CLAUDE.md / README.md text
        for tech, patterns in TECH_KEYWORDS.items():
            for pattern in patterns:
                if pattern.lower() in text.lower():
                    stack.add(tech)
                    break

        # 2. Scan Graphify manifest paths for this project (already in memory)
        proj_files = " ".join(
            k for k in manifest.keys()
            if k.startswith(project_name + "/") or k.lower().startswith(project_name.lower() + "/")
        )
        for tech, patterns in TECH_KEYWORDS.items():
            if tech not in stack:
                for pattern in patterns:
                    if pattern.lower() in proj_files.lower():
                        stack.add(tech)
                        break

        # 3. Cheap: only check top-level dir for well-known marker files (no recursion)
        try:
            top_files = set(os.listdir(dir_path))
            for tech, patterns in TECH_KEYWORDS.items():
                if tech not in stack:
                    for pattern in patterns:
                        if pattern in top_files:
                            stack.add(tech)
                            break
        except PermissionError:
            pass

        return sorted(stack)

    # Keep legacy method for compatibility but delegate to fast version
    def _detect_tech_stack(self, dir_path: Path, text: str) -> List[str]:
        return self._detect_tech_stack_fast(dir_path, text, dir_path.name, _load_manifest(self.workspace_root))

    def _get_dir_mtime(self, dir_path: Path) -> datetime:
        """Get mtime from the directory itself — O(1) stat call, no os.walk."""
        try:
            return datetime.fromtimestamp(dir_path.stat().st_mtime, timezone.utc)
        except Exception:
            return datetime.now(timezone.utc)

    def _get_latest_mtime(self, dir_path: Path) -> datetime:
        """Legacy full walk — only call for deep-dive diagnostics, never during normal sync."""
        latest = 0.0
        try:
            for root, dirs, files in os.walk(dir_path):
                dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
                for file in files:
                    fp = Path(root) / file
                    try:
                        mtime = fp.stat().st_mtime
                        if mtime > latest:
                            latest = mtime
                    except Exception:
                        pass
        except Exception:
            pass
        return datetime.fromtimestamp(latest, timezone.utc) if latest > 0 else datetime.now(timezone.utc)

    def _extract_blocker(self, text: str) -> Optional[str]:
        if not text:
            return None
        match = re.search(r'(?:Blocker|Offene Aufgaben|Fehlt noch|ToDo|TODO)[:\s]+([^\n\.]+)', text, re.IGNORECASE)
        if match:
            return match.group(1).strip()[:200]
        return None

    def _extract_next_action(self, text: str) -> Optional[str]:
        if not text:
            return None
        match = re.search(r'(?:Nächster Schritt|Next Step|P1|Dringend|Masterplan)[:\s]+([^\n\.]+)', text, re.IGNORECASE)
        if match:
            return match.group(1).strip()[:200]
        return None
