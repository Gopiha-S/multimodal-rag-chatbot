"""
Route for the "paste a link in the message bar" feature.
Frontend calls this as soon as it detects a URL pasted into the input —
before the user even hits send — to show an inline preview card.
The extracted content is also indexed immediately so it's retrievable.
"""
from fastapi import APIRouter, HTTPException

from models.schemas import LinkExtractRequest, LinkExtractResponse
from services.link_service import extract_link_content
from embeddings import text_embedder
from database import metadata_store
from database.vector_store import get_index

router = APIRouter(prefix="/link", tags=["link"])


@router.post("/extract", response_model=LinkExtractResponse)
async def extract_link(req: LinkExtractRequest, conversation_id: str = "default"):
    try:
        data = await extract_link_content(req.url)
    except Exception as e:
        raise HTTPException(400, f"Could not fetch link: {e}")

    chunks = text_embedder.chunk_text(data["content"])
    vectors = text_embedder.embed_texts_batch(chunks)
    first_faiss_id = None
    for chunk, vec in zip(chunks, vectors):
        faiss_id = metadata_store.next_faiss_id()
        get_index("text").add(
            vec, faiss_id, {"source_ref": data["url"], "snippet": chunk[:300]}
        )
        first_faiss_id = first_faiss_id or faiss_id

    attachment_id = metadata_store.create_attachment(
        conversation_id, "link", data["url"], first_faiss_id or -1, data["content"]
    )

    return LinkExtractResponse(
        attachment_id=attachment_id,
        url=data["url"],
        title=data["title"],
        snippet=data["snippet"],
        status="indexed",
    )