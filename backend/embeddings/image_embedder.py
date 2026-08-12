"""
Image embedding using SigLIP (Sigmoid Loss for Language-Image Pretraining).
SigLIP has both an image tower and a text tower, so we can embed images
for storage and embed the user's text query into the SAME space for search.
"""
import numpy as np
from PIL import Image
from functools import lru_cache

_model = None
_processor = None


def _to_vector(output) -> "np.ndarray":
    """
    Extracts a flat numpy vector from a get_*_features() call, handling
    both the pre-5.0 transformers API (raw tensor returned directly) and
    the 5.0+ API (BaseModelOutputWithPooling object — use .pooler_output).
    """
    tensor = output.pooler_output if hasattr(output, "pooler_output") else output
    return tensor.detach().numpy().flatten()


def _load():
    """Lazy-load the model on first use so app startup stays fast."""
    global _model, _processor
    if _model is None:
        import torch
        from transformers import AutoModel, AutoProcessor
        from config import settings

        _model = AutoModel.from_pretrained(settings.siglip_model_name)
        _processor = AutoProcessor.from_pretrained(settings.siglip_model_name)
        _model.eval()
    return _model, _processor


def embed_image(image_path: str) -> np.ndarray:
    """Embed a single image file into the SigLIP joint embedding space."""
    import torch

    model, processor = _load()
    image = Image.open(image_path).convert("RGB")
    inputs = processor(images=image, return_tensors="pt")
    with torch.no_grad():
        features = model.get_image_features(**inputs)
    vec = _to_vector(features)
    return vec / (np.linalg.norm(vec) + 1e-8)


def embed_text_for_image_search(query_text: str) -> np.ndarray:
    """
    Embed a text query using SigLIP's text tower so it lands in the same
    space as embed_image() outputs — this is what makes cross-modal
    text->image retrieval work.
    """
    import torch

    model, processor = _load()
    inputs = processor(
        text=[query_text], padding="max_length", truncation=True, return_tensors="pt"
    )
    with torch.no_grad():
        features = model.get_text_features(**inputs)
    vec = _to_vector(features)
    return vec / (np.linalg.norm(vec) + 1e-8)