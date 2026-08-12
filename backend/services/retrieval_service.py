"""
Cross-modal retrieval: embeds the user's query once per modality's own
text tower, searches that modality's FAISS index, then merges results
into a single ranked list. Scores are NOT directly comparable across
modalities (each embedding model has its own similarity distribution),
so we normalize per-modality before merging — a simple min-max rescale
against that modality's own returned scores.
"""
from database.vector_store import get_index
from embeddings import image_embedder, audio_embedder, video_embedder, text_embedder
from config import settings


def _normalize(results: list[dict]) -> list[dict]:
    if not results:
        return results
    scores = [r["score"] for r in results]
    lo, hi = min(scores), max(scores)
    span = (hi - lo) or 1e-8
    for r in results:
        r["norm_score"] = (r["score"] - lo) / span
    return results


def retrieve_context(query_text: str, top_k: int = None) -> list[dict]:
    top_k = top_k or settings.top_k_per_modality
    merged = []

    # --- Image (SigLIP) ---
    try:
        q_vec = image_embedder.embed_text_for_image_search(query_text)
        img_results = _normalize(get_index("image").search(q_vec, top_k))
        for r in img_results:
            merged.append({"modality": "image", **r})
    except Exception as e:
        print(f"[retrieval] image search skipped: {e}")

    # --- Audio (CLAP) ---
    try:
        q_vec = audio_embedder.embed_text_for_audio_search(query_text)
        aud_results = _normalize(get_index("audio").search(q_vec, top_k))
        for r in aud_results:
            merged.append({"modality": "audio", **r})
    except Exception as e:
        print(f"[retrieval] audio search skipped: {e}")

    # --- Video (InternVideo2) ---
    try:
        q_vec = video_embedder.embed_text_for_video_search(query_text)
        vid_results = _normalize(get_index("video").search(q_vec, top_k))
        for r in vid_results:
            merged.append({"modality": "video", **r})
    except Exception as e:
        print(f"[retrieval] video search skipped: {e}")

    # --- Text (PDF + link content, sentence-transformers) ---
    try:
        q_vec = text_embedder.embed_text(query_text)
        txt_results = _normalize(get_index("text").search(q_vec, top_k))
        for r in txt_results:
            merged.append({"modality": "text", **r})
    except Exception as e:
        print(f"[retrieval] text search skipped: {e}")

    merged.sort(key=lambda r: r.get("norm_score", r["score"]), reverse=True)
    return merged[: top_k * 2]  # cap total context passed to Gemini
