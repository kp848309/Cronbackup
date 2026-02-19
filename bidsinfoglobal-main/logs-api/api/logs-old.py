from fastapi import APIRouter, HTTPException, Query, Request, Depends
from fastapi.responses import StreamingResponse, FileResponse, PlainTextResponse, JSONResponse
from pathlib import Path
import os
import time
import zipfile
import tempfile
import re
import shutil
from collections import defaultdict

logs_router = APIRouter()

LOGS_BASE = Path(os.environ.get("LOGS_BASE", "/app/logs"))
API_KEY = os.environ.get("LOGS_API_KEY", "bids-logs-2025-docker")

def api_key_auth(request: Request):
    key = request.headers.get("x-api-key")
    if not key or key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

def extract_date_from_filename(filename: str) -> str:
    """Extract date from filename in format YYYY-MM-DD"""
    # Pattern to match date in format YYYY-MM-DD
    date_pattern = r'(\d{4}-\d{2}-\d{2})'
    match = re.search(date_pattern, filename)
    if match:
        return match.group(1)
    return None

def get_logs_by_date():
    """Get all logs grouped by date from filenames"""
    logs_by_date = defaultdict(list)
    
    if not LOGS_BASE.exists():
        return logs_by_date
    
    for log_file in LOGS_BASE.glob("*.log"):
        date = extract_date_from_filename(log_file.name)
        if date:
            logs_by_date[date].append(log_file.name)
    
    return logs_by_date

@logs_router.get("/logs/dates")
def list_dates(dep=Depends(api_key_auth)):
    try:
        logs_by_date = get_logs_by_date()
        dates = sorted(logs_by_date.keys(), reverse=True)  # Most recent first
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
    try:
        logs_by_date = get_logs_by_date()
        if date not in logs_by_date:
            return JSONResponse({
                "status": False,
                "message": "Date not found",
                "result": []
            }, status_code=404)
        
        logs = sorted(logs_by_date[date])
        return JSONResponse({
            "status": True,
            "message": "Logs fetched successfully",
            "result": logs
        })
    except Exception as e:
        return JSONResponse({
            "status": False,
            "message": str(e),
            "result": []
        }, status_code=500)

@logs_router.get("/logs/{date}/{filename}")
def get_log(date: str, filename: str, dep=Depends(api_key_auth)):
    # Verify the filename contains the specified date
    if not filename.endswith(f"{date}.log") and not f"_{date}-" in filename:
        return JSONResponse({
            "status": False,
            "message": "Invalid filename for the specified date",
            "result": None
        }, status_code=400)
    
    log_file = LOGS_BASE / filename
    if not log_file.exists():
        return JSONResponse({
            "status": False,
            "message": "Log file not found",
            "result": None
        }, status_code=404)
    return FileResponse(str(log_file), media_type="text/plain")

@logs_router.get("/logs/{date}/{filename}/tail")
def tail_log(date: str, filename: str, lines: int = Query(100, ge=1, le=1000), dep=Depends(api_key_auth)):
    # Verify the filename contains the specified date
    if not filename.endswith(f"{date}.log") and not f"_{date}-" in filename:
        return JSONResponse({
            "status": False,
            "message": "Invalid filename for the specified date",
            "result": None
        }, status_code=400)
    
    log_file = LOGS_BASE / filename
    if not log_file.exists():
        return JSONResponse({
            "status": False,
            "message": "Log file not found",
            "result": None
        }, status_code=404)
    
    try:
        with open(log_file, "r") as f:
            content = f.readlines()[-lines:]
        return PlainTextResponse("".join(content))
    except Exception as e:
        return JSONResponse({
            "status": False,
            "message": f"Error reading log file: {str(e)}",
            "result": None
        }, status_code=500)

@logs_router.get("/logs/{date}/{filename}/stream")
def stream_log(date: str, filename: str, dep=Depends(api_key_auth)):
    # Verify the filename contains the specified date
    if not filename.endswith(f"{date}.log") and not f"_{date}-" in filename:
        return JSONResponse({
            "status": False,
            "message": "Invalid filename for the specified date",
            "result": None
        }, status_code=400)
    
    log_file = LOGS_BASE / filename
    if not log_file.exists():
        return JSONResponse({
            "status": False,
            "message": "Log file not found",
            "result": None
        }, status_code=404)
    
    def event_stream():
        try:
            with open(log_file, "r") as f:
                f.seek(0, os.SEEK_END)
                while True:
                    line = f.readline()
                    if line:
                        yield f"data: {line}\n\n"
                    else:
                        time.sleep(1)
        except Exception as e:
            yield f"data: Error: {str(e)}\n\n"
    
    return StreamingResponse(event_stream(), media_type="text/event-stream")

@logs_router.get("/logs-download/{date}/all.zip")
def download_all_logs_zip(date: str, dep=Depends(api_key_auth)):
    try:
        logs_by_date = get_logs_by_date()
        if date not in logs_by_date:
            return JSONResponse({
                "status": False,
                "message": "Date not found",
                "result": None
            }, status_code=404)
        
        log_filenames = logs_by_date[date]
        if not log_filenames:
            return JSONResponse({
                "status": False,
                "message": "No log files found for this date",
                "result": None
            }, status_code=404)
        
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
        zip_path = tmp.name
        tmp.close()
        
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for filename in log_filenames:
                log_file = LOGS_BASE / filename
                if log_file.exists():
                    zipf.write(log_file, arcname=filename)
        
        return FileResponse(
            zip_path,
            media_type="application/zip",
            filename=f"{date}_logs.zip",
            headers={"Content-Disposition": f"attachment; filename={date}_logs.zip"}
        )
    except Exception as e:
        return JSONResponse({
            "status": False,
            "message": f"Error creating zip file: {str(e)}",
            "result": None
        }, status_code=500)

@logs_router.delete("/logs/{date}")
def delete_date_logs(date: str, dep=Depends(api_key_auth)):
    """Delete all logs for a specific date"""
    try:
        logs_by_date = get_logs_by_date()
        if date not in logs_by_date:
            return JSONResponse({
                "status": False,
                "message": "Date not found",
                "result": None
            }, status_code=404)
        
        log_filenames = logs_by_date[date]
        if not log_filenames:
            return JSONResponse({
                "status": False,
                "message": "No log files found for this date",
                "result": None
            }, status_code=404)
        
        deleted_files = []
        failed_deletions = []
        
        for filename in log_filenames:
            log_file = LOGS_BASE / filename
            if log_file.exists():
                try:
                    # Get file size before deletion
                    file_size = log_file.stat().st_size
                    log_file.unlink()
                    deleted_files.append({
                        "filename": filename,
                        "size_bytes": file_size
                    })
                except Exception as e:
                    failed_deletions.append({
                        "filename": filename,
                        "error": str(e)
                    })
        
        return JSONResponse({
            "status": True,
            "message": f"Successfully deleted {len(deleted_files)} log files for date {date}",
            "result": {
                "date": date,
                "deleted_files": deleted_files,
                "failed_deletions": failed_deletions,
                "total_deleted": len(deleted_files),
                "total_failed": len(failed_deletions)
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
        # Verify the filename contains the specified date
        if not filename.endswith(f"{date}.log") and not f"_{date}-" in filename:
            return JSONResponse({
                "status": False,
                "message": "Invalid filename for the specified date",
                "result": None
            }, status_code=400)
        
        log_file = LOGS_BASE / filename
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