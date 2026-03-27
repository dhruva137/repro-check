"""FastAPI web server for repro-check with model switching."""

import asyncio
import json
import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
import httpx

from repro_check.config import settings
from repro_check.agent.orchestrator import ReproCheckAgent

logger = logging.getLogger(__name__)

app = FastAPI(
    title="repro-check",
    description="AI-powered ML paper reproducibility auditor",
    version="0.1.0"
)

# Global state
current_model = settings.ollama_model
audit_results = {}
audit_status = {}


@app.get("/")
async def root():
    """Serve the web UI."""
    web_dir = Path(__file__).parent / "static"
    index_file = web_dir / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "repro-check web UI"}


@app.get("/api/models")
async def list_models():
    """List available models."""
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{settings.ollama_url}/api/tags")
            data = response.json()
            models = [m.get("name", "").split(":")[0] for m in data.get("models", [])]
            
            return {
                "provider": "ollama",
                "current_model": current_model,
                "available_models": list(set(models)),  # Remove duplicates
                "url": settings.ollama_url
            }
    except Exception as e:
        logger.warning(f"Failed to fetch Ollama models: {e}")
        return {
            "provider": "ollama",
            "current_model": current_model,
            "available_models": [current_model],
            "error": str(e)
        }


@app.post("/api/models/switch")
async def switch_model(model_name: str):
    """Switch to a different model."""
    global current_model
    
    # Validate model exists on Ollama
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{settings.ollama_url}/api/tags")
            data = response.json()
            available = [m.get("name", "").split(":")[0] for m in data.get("models", [])]
            
            if model_name not in available:
                raise HTTPException(
                    status_code=400,
                    detail=f"Model {model_name} not available. Available: {available}"
                )
            
            current_model = model_name
            settings.ollama_model = model_name
            
            return {
                "status": "switched",
                "current_model": current_model,
                "message": f"Switched to {model_name}"
            }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/audit/start")
async def start_audit(repo_url: str, background_tasks: BackgroundTasks):
    """Start an audit job."""
    from uuid import uuid4
    
    audit_id = str(uuid4())[:8]
    audit_status[audit_id] = {
        "status": "running",
        "repo_url": repo_url,
        "model": current_model,
        "progress": 0,
        "message": "Cloning repository..."
    }
    
    # Run audit in background
    background_tasks.add_task(
        _run_audit_background,
        audit_id=audit_id,
        repo_url=repo_url
    )
    
    return {
        "audit_id": audit_id,
        "status": "queued",
        "message": f"Audit {audit_id} queued"
    }


async def _run_audit_background(audit_id: str, repo_url: str):
    """Run audit in background."""
    try:
        agent = ReproCheckAgent(provider="ollama")
        
        # Update status
        audit_status[audit_id]["progress"] = 25
        audit_status[audit_id]["message"] = "Scanning repository..."
        
        report = await agent.run_audit(repo_url)
        
        # Update status
        audit_status[audit_id]["progress"] = 100
        audit_status[audit_id]["status"] = "completed"
        audit_status[audit_id]["message"] = "Audit complete!"
        audit_results[audit_id] = report.model_dump() if hasattr(report, 'model_dump') else report
        
        logger.info(f"Audit {audit_id} completed")
    except Exception as e:
        logger.error(f"Audit {audit_id} failed: {e}")
        audit_status[audit_id]["status"] = "failed"
        audit_status[audit_id]["message"] = str(e)


@app.get("/api/audit/{audit_id}")
async def get_audit_status(audit_id: str):
    """Get audit status and results."""
    if audit_id not in audit_status:
        raise HTTPException(status_code=404, detail="Audit not found")
    
    status = audit_status[audit_id]
    result = audit_results.get(audit_id)
    
    return {
        "audit_id": audit_id,
        "status": status["status"],
        "progress": status.get("progress", 0),
        "message": status.get("message", ""),
        "repo_url": status.get("repo_url"),
        "model_used": status.get("model"),
        "result": result
    }


@app.get("/api/health")
async def health():
    """Health check."""
    try:
        async with httpx.AsyncClient(timeout=2) as client:
            response = await client.get(f"{settings.ollama_url}/api/tags")
            ollama_ok = response.status_code == 200
    except:
        ollama_ok = False
    
    return {
        "status": "healthy",
        "ollama": "connected" if ollama_ok else "disconnected",
        "current_model": current_model
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        log_level="info"
    )
