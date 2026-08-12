"""
Main chat endpoint. Retrieves cross-modal context relevant to the user's
message, then generates a grounded answer via Gemini.

Also detects image-generation intent directly in the message text (e.g.
"generate a monkey image", "draw me a sunset") and routes those requests
to the Hugging Face image generator instead of treating them as a normal
text query - otherwise Gemini just replies that it can't create images,
since /chat has no tool-use wiring to the image service on its own.
"""
import re
import asyncio
import base64
import uuid
import httpx
from pathlib import Path
from fastapi import APIRouter, HTTPException
from google.genai import errors as genai_errors

from config import settings
from models.schemas import (
    ChatRequest,
    ChatResponse,
    RetrievedChunk,
    ConversationSummary,
    MessageModel,
    DeleteConversationResponse,
)
from services.retrieval_service import retrieve_context
from services.gemini_service import generate_answer as gemini_generate_answer
from services.openai_service import generate_answer as openai_generate_answer
from services.image_gen_service import generate_image, ImageGenerationError
from services.pdf_gen_service import generate_pdf
from embeddings import image_embedder, text_embedder
from database import metadata_store
from database.vector_store import get_index


def _build_attachment_context(attachment_ids: list[str]) -> list[str]:
    context_items: list[str] = []
    seen = set()
    for attachment_id in attachment_ids or []:
        if attachment_id in seen:
            continue
        seen.add(attachment_id)
        att = metadata_store.get_attachment(attachment_id)
        if not att or not att.get("extracted_text"):
            continue
        text = att["extracted_text"].strip()
        if not text:
            continue
        if len(text) > 2000:
            text = text[:2000].rsplit(" ", 1)[0] + "..."
        context_items.append(
            f"[ATTACHMENT {attachment_id} | modality={att['modality']} | source={att['source_ref']}]: {text}"
        )
    return context_items


def _get_context(req: "ChatRequest") -> tuple[list[dict], list[str]]:
    """
    Decides what context the answer is grounded on.

    - If the request references specific attachment_ids (i.e. the user just
      uploaded something), scope STRICTLY to those attachments. Skip the
      broad FAISS search entirely so old, unrelated chunks from earlier
      uploads can't leak into the answer.
    - Otherwise (no attachment_ids), fall back to the normal broad semantic
      search over everything indexed so far.
    """
    additional_context = _build_attachment_context(req.attachment_ids or [])
    if req.attachment_ids:
        return [], additional_context
    return retrieve_context(req.message), additional_context


router = APIRouter(prefix="/chat", tags=["chat"])

IMAGE_INTENT_PATTERN = re.compile(
    r"\b(generate|create|draw|make|imagine|paint)\b.{0,40}\b"
    r"(image|picture|photo|art|illustration|drawing)\b",
    re.IGNORECASE,
)

PDF_INTENT_PATTERN = re.compile(
    r"\b(generate|create|make|give|write|provide|download)\b.{0,40}\b"
    r"(pdf|document|report|guide|ebook|handout)\b",
    re.IGNORECASE,
)

AUDIO_INTENT_PATTERN = re.compile(
    r"\b(generate|create|make|give|speak|say|play)\b.{0,40}\b"
    r"(audio|voice|speech|podcast|mp3|wav|sound|clip)\b",
    re.IGNORECASE,
)


def _extract_image_prompt(message: str) -> str:
    cleaned = re.sub(
        r"\b(generate|create|draw|make|imagine|paint)\b\s*(me|an?|the)?\s*",
        "",
        message,
        flags=re.IGNORECASE,
    )
    return cleaned.strip() or message


def _extract_pdf_prompt(message: str) -> str:
    cleaned = re.sub(
        r"\b(generate|create|make|give|write|provide|download)\b\s*(me|an?|the)?\s*",
        "",
        message,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\s*\b(pdf|document|report|guide|ebook|handout)\b\s*$",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned.strip() or message


@router.post("", response_model=ChatResponse)
async def chat(req: ChatRequest):
    try:
        metadata_store.add_message(req.conversation_id, "user", req.message)

        if IMAGE_INTENT_PATTERN.search(req.message):
            prompt = _extract_image_prompt(req.message)
            try:
                image_path = await asyncio.to_thread(generate_image, prompt)
            except ImageGenerationError as e:
                answer = f"I couldn't generate that image: {e}"
                metadata_store.add_message(req.conversation_id, "assistant", answer)
                return ChatResponse(answer=answer, sources=[])

            try:
                vector = image_embedder.embed_image(image_path)
                faiss_id = metadata_store.next_faiss_id()
                get_index("image").add(
                    vector, faiss_id, {"source_ref": Path(image_path).name, "prompt": prompt}
                )
                metadata_store.create_attachment(
                    req.conversation_id, "image", Path(image_path).name, faiss_id, prompt
                )
            except Exception as e:
                print(f"[chat] generated image indexing failed (image still usable): {e}")

            image_url = f"{settings.public_base_url}/files/generated/{Path(image_path).name}"
            answer = f"Here's the image you asked for: {prompt}"
            metadata_store.add_message(req.conversation_id, "assistant", answer, image_url=image_url)
            return ChatResponse(answer=answer, sources=[], image_url=image_url)

        if PDF_INTENT_PATTERN.search(req.message):
            prompt = _extract_pdf_prompt(req.message)
            try:
                pdf_path = await asyncio.to_thread(generate_pdf, prompt)
            except Exception as e:
                answer = f"I couldn't generate that PDF: {e}"
                metadata_store.add_message(req.conversation_id, "assistant", answer)
                return ChatResponse(answer=answer, sources=[])

            try:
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

                metadata_store.create_attachment(
                    req.conversation_id,
                    "pdf",
                    Path(pdf_path).name,
                    first_faiss_id or -1,
                    prompt,
                )
            except Exception as e:
                print(f"[chat pdf gen] indexing failed (PDF still generated): {e}")

            overview_prompt = f"Create a short bulleted list of 5 to 10 key topics covered in a PDF document about '{prompt}'. Keep the list concise and clean, with standard asterisks (*) for bullets. Do not include introductory text, just the list."
            overview = ""
            try:
                if req.model == "openai":
                    from services.openai_service import get_client
                    openai_client = get_client()
                    resp = openai_client.chat.completions.create(
                        model=settings.openai_chat_model,
                        messages=[
                            {"role": "system", "content": "You are a helpful assistant. Provide a brief bulleted list of topics for the user's PDF document."},
                            {"role": "user", "content": overview_prompt}
                        ]
                    )
                    overview = resp.choices[0].message.content or ""
                else:
                    from services.gemini_client import generate_content_with_retry
                    resp = generate_content_with_retry(
                        model=settings.gemini_chat_model,
                        contents=overview_prompt
                    )
                    overview = resp.text or ""
            except Exception as e:
                print(f"[chat pdf gen] overview generation failed: {e}")

            if not overview.strip():
                overview = "* Overview of the topic\n* Key definitions\n* Examples and cases\n* Summary and conclusions"

            title = " ".join(word.capitalize() for word in prompt.split())
            answer = f"Done! I created a **{title} PDF** covering:\n\n{overview.strip()}"
            pdf_url = f"{settings.public_base_url}/files/generated/{Path(pdf_path).name}"

            metadata_store.add_message(req.conversation_id, "assistant", answer, pdf_url=pdf_url)
            return ChatResponse(answer=answer, sources=[], pdf_url=pdf_url)

        if AUDIO_INTENT_PATTERN.search(req.message):
            # 1. First run retrieval and generate a normal text response
            history = metadata_store.get_conversation_history(req.conversation_id)
            context_chunks, additional_context = _get_context(req)
            if req.model == "openai":
                answer = openai_generate_answer(req.message, context_chunks, history, additional_context)
            else:
                answer = gemini_generate_answer(req.message, context_chunks, history, additional_context)

            # 2. Call Sarvam TTS to generate voice for this answer (truncated to 2500 chars)
            tts_text = answer[:2500]
            audio_url = None
            try:
                tts_url = "https://api.sarvam.ai/text-to-speech"
                tts_headers = {
                    "api-subscription-key": settings.sarvam_api_key,
                    "Content-Type": "application/json"
                }
                tts_payload = {
                    "text": tts_text,
                    "language_code": "en-IN",
                    "speaker": "shubh",
                    "model": "bulbul:v3",
                    "pace": 1.0
                }
                async with httpx.AsyncClient() as client:
                    resp = await client.post(tts_url, headers=tts_headers, json=tts_payload, timeout=30.0)
                if resp.status_code == 200:
                    tts_data = resp.json()
                    audios = tts_data.get("audios", [])
                    if audios and len(audios) > 0:
                        filename = f"{uuid.uuid4()}.wav"
                        dest_path = settings.generated_dir / filename
                        with open(dest_path, "wb") as f:
                            f.write(base64.b64decode(audios[0]))
                        audio_url = f"{settings.public_base_url}/files/generated/{filename}"
                else:
                    print(f"[chat] Sarvam TTS call failed: {resp.text}")
            except Exception as e:
                print(f"[chat] Sarvam TTS generation error: {e}")

            metadata_store.add_message(req.conversation_id, "assistant", answer, audio_url=audio_url)

            sources = [
                RetrievedChunk(
                    modality=c["modality"],
                    source_ref=c.get("source_ref", "unknown"),
                    score=c.get("norm_score", c["score"]),
                    snippet=c.get("snippet"),
                )
                for c in context_chunks
            ]
            return ChatResponse(answer=answer, sources=sources, audio_url=audio_url)

        history = metadata_store.get_conversation_history(req.conversation_id)
        context_chunks, additional_context = _get_context(req)
        if req.model == "openai":
            answer = openai_generate_answer(req.message, context_chunks, history, additional_context)
        else:
            answer = gemini_generate_answer(req.message, context_chunks, history, additional_context)

        metadata_store.add_message(req.conversation_id, "assistant", answer)

        sources = [
            RetrievedChunk(
                modality=c["modality"],
                source_ref=c.get("source_ref", "unknown"),
                score=c.get("norm_score", c["score"]),
                snippet=c.get("snippet"),
            )
            for c in context_chunks
        ]
        return ChatResponse(answer=answer, sources=sources)

    except genai_errors.ServerError:
        raise HTTPException(
            503,
            "Gemini is temporarily overloaded for this model. This usually "
            "resolves within a minute - please try again shortly.",
        )
    except Exception as e:
        raise HTTPException(500, f"Chat failed: {e}")


@router.get("/conversations", response_model=list[ConversationSummary])
def get_conversations():
    try:
        conversations = metadata_store.get_all_conversations()
        return [
            ConversationSummary(
                conversation_id=c["conversation_id"],
                last_updated=c["last_updated"],
                last_message=c["last_message"],
            )
            for c in conversations
        ]
    except Exception as e:
        raise HTTPException(500, f"Failed to retrieve conversations: {e}")


@router.get("/history/{conversation_id}", response_model=list[MessageModel])
def get_history(conversation_id: str):
    try:
        history = metadata_store.get_conversation_history(conversation_id, limit=50)
        return [
            MessageModel(
                role=h["role"],
                content=h["content"],
                created_at=h["created_at"],
                image_url=h.get("image_url"),
                pdf_url=h.get("pdf_url"),
                audio_url=h.get("audio_url"),
            )
            for h in history
        ]
    except Exception as e:
        raise HTTPException(500, f"Failed to retrieve history: {e}")


@router.delete("/conversation/{conversation_id}", response_model=DeleteConversationResponse)
def delete_conversation(conversation_id: str):
    try:
        metadata_store.delete_conversation(conversation_id)
        return DeleteConversationResponse(
            conversation_id=conversation_id, status="deleted"
        )
    except Exception as e:
        raise HTTPException(500, f"Failed to delete conversation: {e}")