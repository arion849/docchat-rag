"""Document upload + ingestion endpoint.

Flow (to implement):
    1. Validate file type (PDF or TXT) and size.
    2. Extract raw text.
    3. Chunk -> embed -> persist to the vector store.
    4. Return a document_id and chunk count.
"""

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.models.schemas import UploadResponse

router = APIRouter(prefix="/documents", tags=["documents"])

SUPPORTED_TYPES = {"application/pdf", "text/plain"}


@router.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)) -> UploadResponse:
    """Ingest a PDF or TXT file into the vector store.

    TODO:
        - Reject unsupported content types / oversized files.
        - Call services.chunking.extract_text(file).
        - Call services.embeddings + services.vector_store to persist.
        - Generate and return a stable document_id.
    """
    raise HTTPException(status_code=501, detail="Not implemented yet.")
