"""Document upload + ingestion endpoint.

Flow: validate file type/size -> extract text -> chunk -> embed -> persist
to the vector store -> return a document_id and chunk count.
"""

import logging
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app.config import settings
from app.models.schemas import DeleteResponse, DocumentInfo, UploadResponse
from app.rate_limit import limiter
from app.services import chunking, embeddings, sample_doc, vector_store

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

SUPPORTED_TYPES = {"application/pdf", "text/plain", chunking.DOCX_CONTENT_TYPE}


@router.post("/upload", response_model=UploadResponse)
@limiter.limit(lambda: settings.rate_limit_upload)
def upload_document(request: Request, file: UploadFile = File(...)) -> UploadResponse:
    """Ingest a PDF, DOCX, or TXT file into the vector store."""
    if file.content_type not in SUPPORTED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {file.content_type}. "
            "Upload a PDF, DOCX, or TXT file.",
        )

    file_bytes = file.file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(file_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb}MB upload limit.",
        )

    pages = chunking.extract_pages(file_bytes, file.content_type)
    if not any(page.strip() for page in pages):
        raise HTTPException(
            status_code=400, detail="No extractable text found in the file."
        )

    chunks = chunking.chunk_document(
        pages, paginated=file.content_type == "application/pdf"
    )
    vectors = embeddings.embed_texts([chunk.text for chunk in chunks])
    document_id = uuid4().hex
    filename = file.filename or "upload"
    vector_store.add_chunks(document_id, chunks, vectors, filename)

    logger.info(
        "Ingested %s as document_id=%s (%d chunks)",
        file.filename,
        document_id,
        len(chunks),
    )
    return UploadResponse(
        document_id=document_id,
        filename=filename,
        num_chunks=len(chunks),
    )


@router.post("/sample", response_model=UploadResponse)
@limiter.limit(lambda: settings.rate_limit_upload)
def load_sample_document(request: Request) -> UploadResponse:
    """Ingest (idempotently) the built-in sample document."""
    document_id, filename, num_chunks = sample_doc.ensure_sample_ingested()
    return UploadResponse(
        document_id=document_id,
        filename=filename,
        num_chunks=num_chunks,
    )


@router.get("", response_model=list[DocumentInfo])
@limiter.limit(lambda: settings.rate_limit_query)
def list_documents(request: Request) -> list[DocumentInfo]:
    """List the ingested documents, newest first."""
    return [DocumentInfo(**doc) for doc in vector_store.list_documents()]


@router.delete("/{document_id}", response_model=DeleteResponse)
@limiter.limit(lambda: settings.rate_limit_upload)
def delete_document(request: Request, document_id: str) -> DeleteResponse:
    """Delete a document and all of its chunks from the vector store."""
    deleted = vector_store.delete_document(document_id)
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Document not found.")
    logger.info("Deleted document_id=%s (%d chunks)", document_id, deleted)
    return DeleteResponse(document_id=document_id, num_chunks_deleted=deleted)
