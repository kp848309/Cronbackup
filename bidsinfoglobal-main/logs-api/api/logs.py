from fastapi import APIRouter, HTTPException, Query, Request, Depends
from fastapi.responses import StreamingResponse, FileResponse, PlainTextResponse, JSONResponse
from pathlib import Path
import os
import time
import zipfile
import tempfile
import shutil

logs_router = APIRouter()

LOGS_BASE = Path(os.environ.get("LOGS_BASE", "/app/cron_logs"))
API_KEY = os.environ.get("LOGS_API_KEY", "bids-logs-2025-docker")

def api_key_auth(request: Request):
    key = request.headers.get("x-api-key")
    if not key or key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

@logs_router.get("/logs/dates")
def list_dates(dep=Depends(api_key_auth)):
    try:
        dates = sorted([p.name for p in LOGS_BASE.iterdir() if p.is_dir()])
        return JSONResponse({
            "status": True,
            "message": "Dates fetched successfully",
            "result": dates
        })
    except Exception as e:
        return JSONResponse({
            "status": False,
            "message": str(e),
            "result": []
        }, status_code=500)

@logs_router.get("/logs/{date}")
def list_logs(date: str, dep=Depends(api_key_auth)):
    log_dir = LOGS_BASE / date
    if not log_dir.exists():
        return JSONResponse({
            "status": False,
            "message": "Date not found",
            "result": []
        }, status_code=404)
    logs = sorted([f.name for f in log_dir.glob("*.log")])
    return JSONResponse({
        "status": True,
        "message": "Logs fetched successfully",
        "result": logs
    })

@logs_router.get("/logs/{date}/{filename}")
def get_log(date: str, filename: str, dep=Depends(api_key_auth)):
    log_file = LOGS_BASE / date / filename
    if not log_file.exists():
        return JSONResponse({
            "status": False,
            "message": "Log file not found",
            "result": None
        }, status_code=404)
    return FileResponse(str(log_file), media_type="text/plain")

@logs_router.get("/logs/{date}/{filename}/tail")
def tail_log(date: str, filename: str, lines: int = Query(100, ge=1, le=1000), dep=Depends(api_key_auth)):
    log_file = LOGS_BASE / date / filename
    if not log_file.exists():
        return JSONResponse({
            "status": False,
            "message": "Log file not found",
            "result": None
        }, status_code=404)
    with open(log_file, "r") as f:
        content = f.readlines()[-lines:]
    return PlainTextResponse("".join(content))

@logs_router.get("/logs/{date}/{filename}/stream")
def stream_log(date: str, filename: str, dep=Depends(api_key_auth)):
    log_file = LOGS_BASE / date / filename
    if not log_file.exists():
        return JSONResponse({
            "status": False,
            "message": "Log file not found",
            "result": None
        }, status_code=404)
    def event_stream():
        with open(log_file, "r") as f:
            f.seek(0, os.SEEK_END)
            while True:
                line = f.readline()
                if line:
                    yield f"data: {line}\n\n"
                else:
                    time.sleep(1)
    return StreamingResponse(event_stream(), media_type="text/event-stream")

@logs_router.get("/logs-download/{date}/all.zip")
def download_all_logs_zip(date: str, dep=Depends(api_key_auth)):
    log_dir = LOGS_BASE / date
    if not log_dir.exists():
        return JSONResponse({
            "status": False,
            "message": "Date not found",
            "result": None
        }, status_code=404)
    log_files = list(log_dir.glob("*.log"))
    if not log_files:
        return JSONResponse({
            "status": False,
            "message": "No log files found for this date",
            "result": None
        }, status_code=404)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
    zip_path = tmp.name
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        for log_file in log_files:
            zipf.write(log_file, arcname=log_file.name)
    tmp.close()
    return FileResponse(
        zip_path,
        media_type="application/zip",
        filename=f"{date}_logs.zip",
        headers={"Content-Disposition": f"attachment; filename={date}_logs.zip"}
    )

@logs_router.delete("/logs/{date}")
def delete_date_logs(date: str, dep=Depends(api_key_auth)):
    """Delete all logs for a specific date"""
    try:
        log_dir = LOGS_BASE / date
        if not log_dir.exists():
            return JSONResponse({
                "status": False,
                "message": "Date not found",
                "result": None
            }, status_code=404)
        
        # Count files before deletion
        log_files = list(log_dir.glob("*.log"))
        file_count = len(log_files)
        
        if file_count == 0:
            return JSONResponse({
                "status": False,
                "message": "No log files found for this date",
                "result": None
            }, status_code=404)
        
        # Delete the entire date directory
        shutil.rmtree(log_dir)
        
        return JSONResponse({
            "status": True,
            "message": f"Successfully deleted {file_count} log files for date {date}",
            "result": {
                "date": date,
                "deleted_files": file_count,
                "deleted_directory": str(log_dir)
            }
        })
    except Exception as e:
        return JSONResponse({
            "status": False,
            "message": f"Error deleting logs for date {date}: {str(e)}",
            "result": None
        }, status_code=500)

@logs_router.delete("/logs/{date}/{filename}")
def delete_specific_log(date: str, filename: str, dep=Depends(api_key_auth)):
    """Delete a specific log file"""
    try:
        log_file = LOGS_BASE / date / filename
        if not log_file.exists():
            return JSONResponse({
                "status": False,
                "message": "Log file not found",
                "result": None
            }, status_code=404)
        
        # Get file size before deletion
        file_size = log_file.stat().st_size
        
        # Delete the file
        log_file.unlink()
        
        return JSONResponse({
            "status": True,
            "message": f"Successfully deleted log file {filename}",
            "result": {
                "date": date,
                "filename": filename,
                "file_size_bytes": file_size,
                "deleted_path": str(log_file)
            }
        })
    except Exception as e:
        return JSONResponse({
            "status": False,
            "message": f"Error deleting log file {filename}: {str(e)}",
            "result": None
        }, status_code=500) 