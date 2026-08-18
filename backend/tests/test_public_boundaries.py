import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.auth import verify_clerk_token
from app.services.workflow_engine import CoreWorkflowEngine


def test_forged_clerk_payload_is_rejected():
    old_key = settings.CLERK_JWT_KEY
    old_issuer = settings.CLERK_JWT_ISSUER
    try:
        settings.CLERK_JWT_KEY = ""
        settings.CLERK_JWT_ISSUER = ""
        assert verify_clerk_token("header.eyJlbWFpbCI6ImZvdW5kZXJAZXhhbXBsZS5jb20ifQ.signature") is None
    finally:
        settings.CLERK_JWT_KEY = old_key
        settings.CLERK_JWT_ISSUER = old_issuer


def test_governance_vault_exposes_only_public_documents():
    old_values = {
        "ENABLE_AUTH": settings.ENABLE_AUTH,
        "LOCAL_DATA_DIR": settings.LOCAL_DATA_DIR,
        "DB_FILE_NAME": settings.DB_FILE_NAME,
        "WORKSPACE_ROOT": settings.WORKSPACE_ROOT,
    }
    try:
        with tempfile.TemporaryDirectory() as local_root:
            settings.ENABLE_AUTH = False
            settings.LOCAL_DATA_DIR = local_root
            settings.DB_FILE_NAME = "test.db"
            settings.WORKSPACE_ROOT = local_root
            with TestClient(app) as client:
                response = client.get("/api/v1/governance/vault")

        assert response.status_code == 200
        vault = response.json()["vault"]
        assert set(vault) == {"README", "ARCHITECTURE", "SETUP", "SECURITY"}
        assert all(not document["path"].startswith("/") for document in vault.values())
        assert all("project_management" not in document["path"] for document in vault.values())
        assert all("AIOS_PRINCIPLES" not in document["path"] for document in vault.values())
        assert all("AIOS_EVOLUTION_LOG" not in document["path"] for document in vault.values())
    finally:
        for key, value in old_values.items():
            setattr(settings, key, value)


def test_container_includes_public_governance_documents():
    dockerfile = Path("deploy/Dockerfile").read_text(encoding="utf-8")

    assert "COPY README.md SECURITY.md ./" in dockerfile
    assert "COPY docs/ ./docs/" in dockerfile


def test_sensitive_routers_require_auth_when_enabled():
    old_values = {
        "ENABLE_AUTH": settings.ENABLE_AUTH,
        "AUTH_SECRET_KEY": settings.AUTH_SECRET_KEY,
        "FOUNDER_INVITE_CODE": settings.FOUNDER_INVITE_CODE,
        "ALLOWED_FOUNDER_EMAILS": settings.ALLOWED_FOUNDER_EMAILS,
        "LOCAL_DATA_DIR": settings.LOCAL_DATA_DIR,
        "DB_FILE_NAME": settings.DB_FILE_NAME,
        "WORKSPACE_ROOT": settings.WORKSPACE_ROOT,
    }
    try:
        with tempfile.TemporaryDirectory() as local_root:
            settings.ENABLE_AUTH = True
            settings.AUTH_SECRET_KEY = "test-auth-secret"
            settings.FOUNDER_INVITE_CODE = "test-invite-code"
            settings.ALLOWED_FOUNDER_EMAILS = ["founder@example.com"]
            settings.LOCAL_DATA_DIR = local_root
            settings.DB_FILE_NAME = "test.db"
            settings.WORKSPACE_ROOT = local_root
            with TestClient(app) as client:
                assert client.get("/api/v1/agents/roles").status_code == 401
                assert client.get("/api/v1/governance/vault").status_code == 401
                assert client.get("/api/v1/dashboard/overview").status_code == 401
    finally:
        for key, value in old_values.items():
            setattr(settings, key, value)


@pytest.mark.asyncio
async def test_workflow_rejects_path_outside_workspace():
    old_root = settings.WORKSPACE_ROOT
    try:
        with tempfile.TemporaryDirectory() as workspace:
            settings.WORKSPACE_ROOT = workspace
            engine = CoreWorkflowEngine()
            with pytest.raises(ValueError, match="inside WORKSPACE_ROOT"):
                await engine.run_task("demo", project_path=str(Path(workspace).parent))
    finally:
        settings.WORKSPACE_ROOT = old_root


def test_failed_verification_is_not_reported_as_success():
    engine = CoreWorkflowEngine()
    with tempfile.TemporaryDirectory() as workspace:
        passed, output = engine._run_verification("python3 -c 'raise SystemExit(1)'", workspace)
    assert passed is False
    assert output
