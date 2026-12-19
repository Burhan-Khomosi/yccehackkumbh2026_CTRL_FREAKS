"""HOD timetable upload (any common file format). Students get it through the Document Vault."""
import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool

from app import campus_notices as notices
from app.campus_auth import Caller, hod

router = APIRouter(prefix="/timetables", tags=["timetables"])

MAX_BYTES = 20 * 1024 * 1024
# "Any format" except things a browser could run or a computer could execute.
BLOCKED = {".exe", ".bat", ".cmd", ".com", ".msi", ".sh", ".js", ".mjs", ".html", ".htm", ".svg",
           ".php", ".py", ".jar", ".dll", ".scr", ".vbs", ".ps1", ".app", ".apk"}


@router.get("")
def list_timetables(_: Caller = Depends(hod)):
    return {"items": notices.list_timetables()}


@router.post("/upload", status_code=201)
async def upload(
    request: Request,
    filename: str = Query(..., min_length=1, max_length=200),
    department: str = Query(..., min_length=1, max_length=60),
    title: str = Query("", max_length=120),
    who: Caller = Depends(hod),
):
    """The file arrives as the raw request body, so no extra 'python-multipart' package is needed."""
    original = Path(filename.replace("\\", "/")).name          # drops any folder part
    ext = Path(original).suffix.lower()
    if ext in BLOCKED or not re.fullmatch(r"(\.[a-z0-9]{1,8})?", ext):
        raise HTTPException(415, "That file type is not allowed. Use PDF, Excel, CSV, Word or an image.")

    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_BYTES:
        raise HTTPException(413, "That file is larger than 20 MB.")
    data = bytearray()
    async for chunk in request.stream():                         # read in pieces, stop early if too big
        data.extend(chunk)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "That file is larger than 20 MB.")
    if not data:
        raise HTTPException(422, "The file is empty.")

    dept = department.strip()
    # Disk and database work is blocking, so run it off the event loop.
    return await run_in_threadpool(
        notices.publish_timetable, dept, title.strip() or f"{dept} timetable", original, ext, bytes(data), who.ref)


@router.delete("/{timetable_id}")
def withdraw(timetable_id: int, _: Caller = Depends(hod)):
    if not notices.withdraw_timetable(timetable_id):
        raise HTTPException(404, "Timetable not found.")
    return {"ok": True}
