"""
Image generation via Hugging Face's Inference Providers, using the
official `huggingface_hub` library rather than hand-rolled HTTP calls.

NOTE: this project originally called api-inference.huggingface.co
directly, which was fully retired. Then it called router.huggingface.co
directly, but individual models (e.g. FLUX.1-schnell) got dropped from
specific providers (e.g. removed from "hf-inference" on July 15-16,
2026) without notice. Using provider="auto" via the official client
routes around this — it automatically finds a provider currently
serving the requested model instead of hitting one fixed provider/URL.
"""
import uuid
from huggingface_hub import InferenceClient
from config import settings


class ImageGenerationError(Exception):
    pass


def generate_image(prompt: str) -> str:
    """
    Synchronous — call via asyncio.to_thread() from async route handlers,
    since huggingface_hub's InferenceClient is a blocking client.
    """
    if not settings.huggingface_api_key:
        raise ImageGenerationError(
            "HUGGINGFACE_API_KEY is not set — add it to backend/.env"
        )

    client = InferenceClient(api_key=settings.huggingface_api_key, provider="auto")

    try:
        image = client.text_to_image(prompt, model=settings.hf_image_model)
    except Exception as e:
        raise ImageGenerationError(str(e))

    filename = f"{uuid.uuid4()}.png"
    dest = settings.generated_dir / filename
    image.save(dest)  # PIL.Image object
    return str(dest)