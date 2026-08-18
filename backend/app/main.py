import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.database import init_raw_sqlite
from app.api.v1.router import api_v1_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Central Orchestrator and Decision Engine for Solo Founder Project Ecosystem."
)

# CORS Middleware to allow dashboard integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

import asyncio
from app.services.scanner import ProjectScanner

async def background_workspace_watcher():
    """Continuously monitors the workspace directory and auto-syncs on changes."""
    scanner = ProjectScanner(workspace_root=settings.WORKSPACE_ROOT)
    try:
        from watchfiles import awatch
        print(f"[Watcher] Auto-sync file watcher active on: {settings.WORKSPACE_ROOT}")
        async for changes in awatch(settings.WORKSPACE_ROOT, debounce=3000, step=1000):
            # Ignore sqlite db and cache updates
            filtered = [
                c for c in changes 
                if not any(x in c[1] for x in ['.db', '.git', '__pycache__', 'node_modules', '.venv', '.gemini', 'graphify-out'])
            ]
            if filtered:
                print(f"[Watcher] Detected {len(filtered)} file/folder changes. Auto-syncing projects...")
                scanner.sync_workspace()
    except Exception as e:
        print(f"[Watcher] File watcher fallback to interval mode: {e}")
        while True:
            await asyncio.sleep(60)
            try:
                scanner.sync_workspace()
            except Exception:
                pass


@app.on_event("startup")
async def startup_event():
    init_raw_sqlite()
    asyncio.create_task(background_workspace_watcher())


# Include API endpoints
app.include_router(api_v1_router)

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "app_name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database": "local",
        "graphify_available": Path(settings.GRAPHIFY_OUT_PATH).exists()
    }

# Mount static frontend files if built
frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if frontend_dist.exists() and frontend_dist.is_dir():
    app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")
    
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        index_file = frontend_dist / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return {"message": "AIOS Backend Running. Build frontend to view UI."}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=True)
