"""
Handles direct file uploads: image, audio, video, and PDF attachments.
Each is embedded (or extracted+embedded, for PDF) and stored in its
modality's FAISS index + the metadata store.
"""
import shutil
import subprocess
import uuid
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, HTTPException

from config import settings
from models.schemas import UploadResponse
from database import metadata_store
from database.vector_store import get_index
from embeddings import image_embedder, audio_embedder, video_embedder, text_embedder
from services.pdf_service import extract_pdf_text
from services.speech_service import transcribe_video, transcribe_audio

router = APIRouter(prefix="/upload", tags=["upload"])

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
AUDIO_EXT = {".wav", ".mp3", ".flac", ".m4a", ".ogg"}
VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv"}
PDF_EXT = {".pdf"}
# .webm can be audio-only (e.g. a browser mic recorder) or full video -
# extension alone can't tell us, so it's resolved at runtime via ffprobe
# instead of being bucketed into AUDIO_EXT or VIDEO_EXT up front.
AMBIGUOUS_EXT = {".webm"}


def _save_upload(file: UploadFile) -> Path:
    ext = Path(file.filename).suffix.lower()
    dest = settings.uploads_dir / f"{uuid.uuid4()}{ext}"
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    return dest


def _has_video_stream(path: Path) -> bool:
    """
    .webm (and some .mp4) can be audio-only, e.g. from a browser mic
    recorder. Extension alone can't tell us - ask ffprobe whether a
    video stream actually exists before routing to embed_video().
    """
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=codec_type",
                "-of", "csv=p=0",
                str(path),
            ],
            capture_output=True, text=True, timeout=10,
        )
        return result.stdout.strip() == "video"
    except Exception:
        return False


def _resolve_modality(ext: str, dest_path: Path) -> str | None:
    """Returns 'image' | 'audio' | 'video' | 'pdf' | None (unsupported)."""
    if ext in IMAGE_EXT:
        return "image"
    if ext in AUDIO_EXT:
        return "audio"
    if ext in VIDEO_EXT:
        return "video"
    if ext in PDF_EXT:
        return "pdf"
    if ext in AMBIGUOUS_EXT:
        return "video" if _has_video_stream(dest_path) else "audio"
    return None


@router.post("", response_model=UploadResponse)
async def upload_attachment(
    conversation_id: str = Form(...),
    file: UploadFile = File(...),
):
    ext = Path(file.filename).suffix.lower()
    dest_path = _save_upload(file)
    # The REAL, correct, working URL for this file — always use this as
    # source_ref, never the bare filename, so retrieval context (and
    # therefore Gemini's answers) reference a link that actually works
    # instead of guessing/hallucinating a path.
    file_url = f"{settings.public_base_url}/files/uploads/{dest_path.name}"

    modality = _resolve_modality(ext, dest_path)
    if modality is None:
        raise HTTPException(400, f"Unsupported file type: {ext}")

    try:
        if modality == "image":
            vector = image_embedder.embed_image(str(dest_path))
            extracted_text = None

        elif modality == "audio":
            vector = audio_embedder.embed_audio(str(dest_path))
            try:
                extracted_text = transcribe_audio(str(dest_path))
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"[upload audio] transcription failed: {e}")
                extracted_text = None

        elif modality == "video":
            vector = video_embedder.embed_video(str(dest_path))

            # 1. Transcribe the audio from the video
            try:
                transcript = transcribe_video(str(dest_path))
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"[upload video] transcription failed: {e}")
                transcript = None

            # 2. Generate a visual caption using Gemini Vision
            try:
                caption = video_embedder.caption_video(str(dest_path))
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"[upload video] captioning failed: {e}")
                caption = None

            # 3. Combine both outputs into structured text context
            content_parts = []
            if caption:
                content_parts.append(f"Visual Content Description:\n{caption}")
            if transcript:
                content_parts.append(f"Audio Transcript:\n{transcript}")

            extracted_text = "\n\n".join(content_parts) if content_parts else None

        elif modality == "pdf":
            extracted_text = extract_pdf_text(str(dest_path))
            # PDFs are stored in the TEXT index (chunked), not their own index.
            # Batch-embed all chunks in ONE Gemini call instead of looping
            # one call per chunk — conserves free-tier request quota.
            chunks = text_embedder.chunk_text(extracted_text)
            vectors = text_embedder.embed_texts_batch(chunks)
            first_faiss_id = None
            for chunk, vec in zip(chunks, vectors):
                faiss_id = metadata_store.next_faiss_id()
                get_index("text").add(
                    vec, faiss_id, {"source_ref": file_url, "snippet": chunk[:300]}
                )
                first_faiss_id = first_faiss_id or faiss_id
            attachment_id = metadata_store.create_attachment(
                conversation_id, "pdf", file_url, first_faiss_id or -1, extracted_text
            )
            return UploadResponse(
                attachment_id=attachment_id,
                modality="pdf",
                filename=file.filename,
                file_url=file_url,
                status="indexed",
            )

        faiss_id = metadata_store.next_faiss_id()
        meta = {"source_ref": file_url}
        if extracted_text:
            meta["snippet"] = extracted_text[:300]
        get_index(modality).add(vector, faiss_id, meta)

        if modality in ("video", "audio") and extracted_text:
            text_chunks = text_embedder.chunk_text(extracted_text)
            text_vectors = text_embedder.embed_texts_batch(text_chunks)
            for chunk, vec in zip(text_chunks, text_vectors):
                text_faiss_id = metadata_store.next_faiss_id()
                get_index("text").add(
                    vec,
                    text_faiss_id,
                    {"source_ref": file_url, "snippet": chunk[:300]},
                )

        attachment_id = metadata_store.create_attachment(
            conversation_id, modality, file_url, faiss_id, extracted_text
        )

        return UploadResponse(
            attachment_id=attachment_id,
            modality=modality,
            filename=file.filename,
            file_url=file_url,
            status="indexed",
        )

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(500, f"Failed to process attachment: {e}")