"""
Final answer generation using Gemini, grounded on retrieved multimodal
context assembled by retrieval_service.py.

Uses the shared gemini_client (google-genai SDK + automatic retry on
transient 503 errors) rather than creating its own client directly.
"""
from google.genai import types
from services.gemini_client import generate_content_with_retry
from config import settings

NO_CONTEXT_MESSAGE = (
    "I don't have that in my knowledge. I can only answer based on files, "
    "links, audio, or video you've uploaded — please upload something "
    "relevant, or ask about content you've already shared with me."
)

SYSTEM_INSTRUCTIONS = f"""You are a multimodal RAG assistant. You are given
retrieved context chunks from different modalities (image, audio, video,
document/link text) that were found relevant to the user's question, and/or
attachment context from files the user just uploaded.

STRICT GROUNDING RULE: You may ONLY answer using the retrieved context
and/or attachment context provided below. Do NOT use your own general
knowledge to answer the question, even if you know the answer. If the
retrieved context and attachment context together contain nothing
relevant to the user's question, respond with EXACTLY this sentence and
nothing else:

"{NO_CONTEXT_MESSAGE}"

Do not guess, do not partially answer from general knowledge, and do not
soften this — if the context doesn't cover the question, use that exact
message.

When the context DOES cover the question, answer accurately using only
what's in the context below.

Never write out a raw file path or URL in your answer text (e.g. don't
write "uploads/xyz.pdf" or paste a link inline) — the application
displays source files as clickable cards separately from your answer,
so repeating the path in prose is redundant and looks broken to the
user. Just refer to sources naturally in words, e.g. "the PDF you
uploaded" or "the audio clip about Python."

If the user asks about uploaded audio or video, summarize the actual
spoken content, scenes, and events in that media rather than describing
it as a video file or the retrieval process.
"""


def generate_answer(user_query: str, context_chunks: list[dict], history: list[dict], additional_context: list[str] | None = None) -> str:
    context_block = "\n\n".join(
        f"[{c['modality'].upper()} | source: {c.get('source_ref', 'unknown')} "
        f"| relevance: {c['score']:.2f}]\n{c.get('snippet', '(non-text modality match)')}"
        for c in context_chunks
    ) or "(no relevant context retrieved)"

    history_block = "\n".join(f"{h['role']}: {h['content']}" for h in history[-6:])
    additional_context_block = "\n\n".join(additional_context) if additional_context else ""

    # If there's truly nothing to ground on, skip the API call entirely -
    # deterministic and saves a request instead of hoping Gemini follows
    # the strict-grounding instruction perfectly every time.
    has_context = bool(context_chunks) or bool(additional_context_block)
    if not has_context:
        return NO_CONTEXT_MESSAGE

    prompt = f"""{SYSTEM_INSTRUCTIONS}

Conversation history:
{history_block}

Retrieved context:
{context_block}"""

    if additional_context_block:
        prompt += f"\n\nAttachment context:\n{additional_context_block}"
    prompt += f"\n\nUser question: {user_query}\n\nAnswer:"

    response = generate_content_with_retry(
        model=settings.gemini_chat_model, contents=prompt
    )
    return response.text


def generate_answer_with_links(user_query: str) -> tuple[str, list[dict]]:
    """
    For requests like "give me a link to study AI" — uses Gemini's native
    Google Search grounding so the model can search the web and cite real,
    live URLs, instead of answering from FAISS-indexed content only (which
    only has whatever's been manually uploaded/extracted before).

    Returns (answer_text, [{"title": ..., "url": ...}, ...]).
    """
    response = generate_content_with_retry(
        model=settings.gemini_chat_model,
        contents=user_query,
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())]
        ),
    )

    answer = response.text
    links = []

    try:
        grounding = response.candidates[0].grounding_metadata
        if grounding and grounding.grounding_chunks:
            for chunk in grounding.grounding_chunks:
                if chunk.web:
                    links.append({"title": chunk.web.title, "url": chunk.web.uri})
    except (AttributeError, IndexError):
        pass  # no grounding metadata present — just return the text answer

    return answer, links