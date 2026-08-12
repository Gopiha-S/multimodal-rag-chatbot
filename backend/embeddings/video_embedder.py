"""
Video embedder — stub for InternVideo2.
Instead of a random vector, samples N frames and reuses image_embedder
(SigLIP) to produce a real, semantically meaningful pooled embedding.
Dimension matches whatever image_embedder outputs (check your 'image'
FAISS index dim — 'video' index must use the same dim).
TODO: replace with real InternVideo2 once integrated.
"""
import tempfile
import os
import cv2
import httpx
import numpy as np

from config import settings
from embeddings import image_embedder

_NUM_FRAMES = 8


def _sample_frame_paths(video_path: str, num_frames: int = _NUM_FRAMES) -> list[str]:
    cap = cv2.VideoCapture(video_path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total <= 0:
        cap.release()
        raise ValueError(f"Could not read frames from {video_path}")

    indices = np.linspace(0, total - 1, num=min(num_frames, total), dtype=int)
    frame_paths = []

    for idx in indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
        ok, frame = cap.read()
        if not ok:
            continue
        fd, tmp_path = tempfile.mkstemp(suffix=".jpg")
        os.close(fd)
        cv2.imwrite(tmp_path, frame)
        frame_paths.append(tmp_path)

    cap.release()
    return frame_paths


def embed_video(path: str) -> np.ndarray:
    frame_paths = _sample_frame_paths(path)
    if not frame_paths:
        raise ValueError(f"No frames extracted from {path}")

    try:
        vectors = [np.array(image_embedder.embed_image(fp)) for fp in frame_paths]
    finally:
        for fp in frame_paths:
            os.remove(fp)

    pooled = np.mean(vectors, axis=0)
    pooled = pooled / (np.linalg.norm(pooled) + 1e-8)
    return pooled.astype(np.float32)


def embed_text_for_video_search(query_text: str) -> np.ndarray:
    """Embed a text query into the video embedding space."""
    return image_embedder.embed_text_for_image_search(query_text)


def caption_video(path: str, num_frames: int = 4) -> str:
    """
    Samples a few frames and asks Gemini Vision to describe the video.
    embed_video() alone only produces a similarity vector (no words) -
    this is what gives /chat's attachment context something real to use,
    same role extract_pdf_text() plays for PDFs.
    """
    from google.genai import types
    from services.gemini_client import generate_content_with_retry

    frame_paths = _sample_frame_paths(path, num_frames=num_frames)
    if not frame_paths:
        return ""

    try:
        parts = [
            types.Part.from_text(
                text="These are sequential frames sampled from a video, in order. "
                "Describe what is happening in the video overall, in 3-5 concise sentences."
            )
        ]
        for fp in frame_paths:
            with open(fp, "rb") as f:
                parts.append(types.Part.from_bytes(data=f.read(), mime_type="image/jpeg"))

        resp = generate_content_with_retry(
            model=settings.gemini_chat_model,
            contents=parts,
        )
        return (resp.text or "").strip()
    except Exception as e:
        print(f"[video_embedder] captioning failed: {e}")
        return ""
    finally:
        for fp in frame_paths:
            os.remove(fp)