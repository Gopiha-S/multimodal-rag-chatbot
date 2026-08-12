"""
Voice upload endpoint. Does two things with every recorded/uploaded voice
clip, per your requirements:
  1. Transcribes it to text via Gemini (so it can become a chat message,
     or just be read).
  2. Embeds the raw audio via CLAP and indexes it in the audio FAISS
     index (so it's retrievable by audio-content similarity later,
     same as any other uploaded audio file).

The transcript itself is ALSO chunked and embedded into the text index,
so a later question can retrieve it by semantic text match too — not
just by audio similarity.
"""
import shutil
import uuid
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, HTTPException

from config import settings
from models.schemas import VoiceUploadResponse
from services.speech_service import transcribe_audio
from embeddings import audio_embedder, text_embedder
from database import metadata_store
from database.vector_store import get_index

router = APIRouter(prefix="/voice", tags=["voice"])


@router.post("/upload", response_model=VoiceUploadResponse)
async def upload_voice(
    conversation_id: str = Form(...),
    file: UploadFile = File(...),
):
    ext = Path(file.filename).suffix.lower() or ".wav"
    dest_path = settings.uploads_dir / f"{uuid.uuid4()}{ext}"
    with open(dest_path, "wb") as f:
        shutil.copyfileobj(file.file, f)
    # The REAL, correct, working URL for this file — used as source_ref
    # so retrieval context (and therefore Gemini's answers) reference a
    # link that actually resolves, instead of Gemini guessing a path.
    audio_url = f"{settings.public_base_url}/files/uploads/{dest_path.name}"

    try:
        # 1. Transcribe
        transcript = transcribe_audio(str(dest_path))

        # 2. Index raw audio via CLAP into the audio index
        audio_vector = audio_embedder.embed_audio(str(dest_path))
        audio_faiss_id = metadata_store.next_faiss_id()
        get_index("audio").add(
            audio_vector,
            audio_faiss_id,
            {
                "source_ref": audio_url,
                "transcript": transcript[:300],
                "snippet": transcript[:300],
            },
        )

        # 3. Also index the transcript text into the text index, so it's
        #    retrievable by semantic text search, not just audio similarity
        transcript_chunks = text_embedder.chunk_text(transcript)
        transcript_vectors = text_embedder.embed_texts_batch(transcript_chunks)
        for chunk, text_vector in zip(transcript_chunks, transcript_vectors):
            text_faiss_id = metadata_store.next_faiss_id()
            get_index("text").add(
                text_vector,
                text_faiss_id,
                {"source_ref": audio_url, "snippet": chunk[:300]},
            )

        attachment_id = metadata_store.create_attachment(
            conversation_id, "audio", audio_url, audio_faiss_id, transcript
        )

        return VoiceUploadResponse(
            attachment_id=attachment_id,
            filename=file.filename,
            audio_url=audio_url,
            transcript=transcript,
            status="transcribed_and_indexed",
        )

    except Exception as e:
        raise HTTPException(500, f"Failed to process voice upload: {e}")