"""Document Vault API: browse/search the catalogue, download files, request official papers."""
import os
import secrets
from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import campus_store as store

router = APIRouter(prefix="/documents", tags=["documents"])


class RequestIn(BaseModel):
    # TODO: once you wire auth, drop this field and take the id from the logged-in user.
    student_ref: str = Field(..., min_length=1, max_length=64)
    doc_type: str = Field(..., max_length=80)
    purpose: str = Field("", max_length=300)


class StatusIn(BaseModel):
    status: str


@router.get("")
def list_documents(q: str = Query("", max_length=100), category: Optional[str] = None):
    return {"items": store.search_documents(q, category), "categories": store.categories()}


@router.get("/types")
def request_types():
    return {"items": store.REQUESTABLE}


# NOTE: the fixed paths below must be declared BEFORE "/{doc_id}" or FastAPI would
# treat the word "requests" as a document id.
@router.post("/requests", status_code=201)
def create_request(body: RequestIn):
    if body.doc_type not in store.REQUESTABLE:
        raise HTTPException(422, "Choose one of the listed document types.")
    return store.create_request(body.student_ref.strip(), body.doc_type, body.purpose.strip())


@router.get("/requests")
def my_requests(student_ref: str = Query(..., min_length=1, max_length=64)):
    return {"items": store.list_requests(student_ref)}


@router.patch("/requests/{request_id}")
def set_status(request_id: int, body: StatusIn, x_admin_key: Optional[str] = Header(None)):
    """Staff-only. Disabled until ZEROMILE_ADMIN_KEY is set in the environment."""
    expected = os.getenv("ZEROMILE_ADMIN_KEY")
    if not expected or not secrets.compare_digest(x_admin_key or "", expected):
        raise HTTPException(403, "Staff only.")
    if body.status not in store.STATUSES:
        raise HTTPException(422, f"Status must be one of {', '.join(store.STATUSES)}.")
    updated = store.update_request_status(request_id, body.status)
    if not updated:
        raise HTTPException(404, "Request not found.")
    return updated


@router.get("/{doc_id}")
def document_detail(doc_id: str):
    doc = store.get_document(doc_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    return doc


@router.get("/{doc_id}/download")
def download(doc_id: str):
    doc = store.get_document(doc_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    path = (store.DOC_DIR / doc["filename"]).resolve()
    # Path-traversal guard: the resolved file must live inside storage/documents.
    if store.DOC_DIR.resolve() not in path.parents or not path.is_file():
        raise HTTPException(404, "This file is not uploaded yet. Ask the office.")
    return FileResponse(path, filename=doc["filename"])
