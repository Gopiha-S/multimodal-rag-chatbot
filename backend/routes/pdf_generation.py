"""
PDF generation endpoint. Generates a document from a text prompt (ChatGPT
writes the content, reportlab renders the actual PDF file), then indexes
the generated content into the text FAISS index — same as uploaded PDFs
— so it's retrievable in later chat turns too.
"""
import asyncio
from pathlib import Path
from fastapi import APIRouter, HTTPException

from config import settings
from models.schemas import PDFGenRequest, PDFGenResponse
from services.pdf_gen_service import generate_pdf, PDFGenerationError
from embeddings import text_embedder
from database import metadata_store
from database.vector_store import get_index

router = APIRouter(prefix="/generate-pdf", tags=["pdf-generation"])


@router.post("", response_model=PDFGenResponse)
async def generate_pdf_route(req: PDFGenRequest):
    try:
        pdf_path = await asyncio.to_thread(generate_pdf, req.prompt)
    except PDFGenerationError as e:
        raise HTTPException(502, f"PDF generation failed: {e}")
    except Exception as e:
        raise HTTPException(500, f"Unexpected error generating PDF: {e}")

    try:
        # Extract the text back out for indexing — reuse the PDF service's
        # own extraction so indexed content matches what's actually in the
        # file.
        from services.pdf_service import extract_pdf_text

        extracted_text = extract_pdf_text(pdf_path)
        first_faiss_id = None
        gen_chunks = text_embedder.chunk_text(extracted_text)
        gen_vectors = text_embedder.embed_texts_batch(gen_chunks)
        for chunk, vec in zip(gen_chunks, gen_vectors):
            faiss_id = metadata_store.next_faiss_id()
            get_index("text").add(
                vec, faiss_id, {"source_ref": Path(pdf_path).name, "snippet": chunk[:300]}
            )
            first_faiss_id = first_faiss_id or faiss_id

        attachment_id = metadata_store.create_attachment(
            req.conversation_id,
            "pdf",
            Path(pdf_path).name,
            first_faiss_id or -1,
            req.prompt,
        )
    except Exception as e:
        # PDF was generated successfully even if indexing fails — don't
        # fail the whole request, just log it.
        print(f"[generate-pdf] indexing failed (PDF still generated): {e}")
        attachment_id = "unindexed"

    pdf_url = f"{settings.public_base_url}/files/generated/{Path(pdf_path).name}"

    return PDFGenResponse(
        attachment_id=attachment_id,
        pdf_url=pdf_url,
        prompt=req.prompt,
        status="generated",
    )
