"""Public documentation API for the repository UI."""
import logging
from pathlib import Path

from fastapi import APIRouter

router = APIRouter(prefix="/governance", tags=["Project Management & Governance"])
logger = logging.getLogger(__name__)

# Keep this list explicit. The endpoint is part of the public UI and must not
# become a general-purpose file reader for the local workspace.
PUBLIC_DOCUMENTS = {
    "README": "README.md",
    "ARCHITECTURE": "docs/architecture.md",
    "SETUP": "docs/setup.md",
    "SECURITY": "SECURITY.md",
}


@router.get("/vault")
async def get_governance_vault_files():
    """Return only the repository documents intended for public readers."""
    repository_root = Path(__file__).resolve().parents[4]

    results = {}
    for key, relative_path in PUBLIC_DOCUMENTS.items():
        path = repository_root / relative_path
        if path.exists():
            try:
                results[key] = {
                    "path": relative_path,
                    "filename": path.name,
                    "content": path.read_text(encoding="utf-8"),
                    "size_bytes": path.stat().st_size,
                    "last_modified": path.stat().st_mtime,
                }
            except Exception:
                logger.exception("Failed reading public document %s", relative_path)
                results[key] = {"error": "Public document is unavailable."}
        else:
            results[key] = {
                "content": f"# {key}\n\nDocument is not available in this checkout."
            }

    return {"vault": results}
