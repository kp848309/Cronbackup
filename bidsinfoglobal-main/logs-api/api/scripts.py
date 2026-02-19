from fastapi import APIRouter, HTTPException, Request, Depends
from fastapi.responses import JSONResponse, PlainTextResponse
from pathlib import Path
import os

scripts_router = APIRouter()

SCRIPTS_BASE = Path(os.environ.get("SCRIPTS_BASE", "/app/scripts"))
API_KEY = os.environ.get("LOGS_API_KEY", "bids-logs-2025-docker")

def api_key_auth(request: Request):
    key = request.headers.get("x-api-key")
    if not key or key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

@scripts_router.get("/scripts/folders")
def list_script_folders(dep=Depends(api_key_auth)):
    try:
        folders = {}
        for item in SCRIPTS_BASE.iterdir():
            if item.is_dir():
                scripts = [f.name for f in item.glob("*.py") if f.is_file()]
                folders[item.name] = scripts
        return JSONResponse({
            "status": True,
            "message": "Script folders and scripts fetched successfully",
            "result": folders
        })
    except Exception as e:
        return JSONResponse({
            "status": False,
            "message": str(e),
            "result": {}
        }, status_code=500)

@scripts_router.get("/scripts/{folder}/{script_name}")
def read_script(folder: str, script_name: str, dep=Depends(api_key_auth)):
    script_path = SCRIPTS_BASE / folder / script_name
    if not script_path.exists() or not script_path.is_file():
        return JSONResponse({
            "status": False,
            "message": "Script not found",
            "result": None
        }, status_code=404)
    try:
        with open(script_path, "r") as f:
            content = f.read()
        return JSONResponse({
            "status": True,
            "message": "Script content fetched successfully",
            "result": content
        })
    except Exception as e:
        return JSONResponse({
            "status": False,
            "message": str(e),
            "result": None
        }, status_code=500) 