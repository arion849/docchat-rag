"""Built-in sample document: lazy, idempotent ingestion with a stable ID.

Lets visitors try the demo in one click without uploading anything. The
sample ships inside the image, so it survives fresh deploys; the stable
document_id + chunk-count check make repeat calls (and restarts) no-ops.
"""

import logging
from pathlib import Path

from app.services import chunking, embeddings, vector_store

logger = logging.getLogger(__name__)

SAMPLE_DOCUMENT_ID = "sample"
SAMPLE_FILENAME = "sample-lease.txt"
_SAMPLE_PATH = Path(__file__).resolve().parent.parent / "assets" / "sample.txt"


def ensure_sample_ingested() -> tuple[str, str, int]:
    """Ingest the bundled sample document if absent/stale; return (id, filename, num_chunks)."""
    metadata = vector_store.first_chunk_metadata(SAMPLE_DOCUMENT_ID)
    if metadata is not None and "start_char" in metadata:
        count = vector_store.document_chunk_count(SAMPLE_DOCUMENT_ID)
        return SAMPLE_DOCUMENT_ID, SAMPLE_FILENAME, count
    if metadata is not None:
        # Stored by an older build without position metadata — re-ingest.
        vector_store.delete_document(SAMPLE_DOCUMENT_ID)
        logger.info("Re-ingesting sample document to add position metadata")

    pages = chunking.extract_pages(_SAMPLE_PATH.read_bytes(), "text/plain")
    chunks = chunking.chunk_document(pages)
    vectors = embeddings.embed_texts([chunk.text for chunk in chunks])
    vector_store.add_chunks(SAMPLE_DOCUMENT_ID, chunks, vectors, SAMPLE_FILENAME)
    logger.info("Ingested sample document (%d chunks)", len(chunks))
    return SAMPLE_DOCUMENT_ID, SAMPLE_FILENAME, len(chunks)
