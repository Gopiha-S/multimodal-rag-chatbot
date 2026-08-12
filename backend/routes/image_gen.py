"""
Image generation endpoint. Generates an image from a text prompt via
Hugging Face's Inference API, then indexes the resulting image into the
SAME image FAISS index used for uploaded images — so generated images
become searchable/retrievable in later chat turns too.
"""
import asyncio
from pathlib import Path
from fastapi import APIRouter, HTTPException

from config import settings
from models.schemas import ImageGenRequest, ImageGenResponse
from services.image_gen_service import generate_image, ImageGenerationError
from embeddings import image_embedder
from database import metadata_store
from database.vector_store import get_index

router = APIRouter(prefix="/generate-image", tags=["image-generation"])


@router.post("", response_model=ImageGenResponse)
async def generate_image_route(req: ImageGenRequest):
    try:
        image_path = await asyncio.to_thread(generate_image, req.prompt)
    except ImageGenerationError as e:
        raise HTTPException(502, f"Image generation failed: {e}")
    except Exception as e:
        raise HTTPException(500, f"Unexpected error generating image: {e}")

    try:
        vector = image_embedder.embed_image(image_path)
        faiss_id = metadata_store.next_faiss_id()
        get_index("image").add(
            vector, faiss_id, {"source_ref": f"generated/{Path(image_path).name}", "prompt": req.prompt}
        )
        attachment_id = metadata_store.create_attachment(
            req.conversation_id, "image", f"generated/{Path(image_path).name}", faiss_id, req.prompt
        )
    except Exception as e:
        # Image was generated successfully even if indexing fails — don't
        # fail the whole request, just log it.
        print(f"[generate-image] indexing failed (image still generated): {e}")
        attachment_id = "unindexed"

    image_url = f"{settings.public_base_url}/files/generated/{Path(image_path).name}"

    return ImageGenResponse(
        attachment_id=attachment_id,
        image_url=image_url,
        prompt=req.prompt,
        status="generated",
    )