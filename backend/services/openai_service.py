"""
Final answer generation using OpenAI (ChatGPT), grounded on retrieved multimodal
context assembled by retrieval_service.py.
"""
from openai import OpenAI
from config import settings

_client = None

def get_client():
    global _client
    if _client is None:
        api_key = settings.openai_api_key or None
        if not api_key:
            import os
            api_key = os.environ.get("OPENAI_API_KEY", None)
        if not api_key or "your_openai_api_key" in api_key.lower():
            raise ValueError("OPENAI_API_KEY is not configured. Please replace the placeholder in your backend/.env file with a valid OpenAI API key.")
        _client = OpenAI(api_key=api_key)
    return _client

SYSTEM_INSTRUCTIONS = """You are a multimodal RAG assistant. You are given
retrieved context chunks from different modalities (image, audio, video,
document/link text) that were found relevant to the user's question.

Your goal is to provide a complete, detailed, and directly helpful answer to the user's question:
1. Use the provided context chunks to ground your answer when the question is related to the uploaded files/content.
2. If the user's question is a general query (e.g., general knowledge, coding assistance, or chat questions like ChatGPT) that is NOT related to the retrieved context or the uploaded files/media, you MUST ignore the retrieved context completely. Answer the question directly and fully using your general knowledge, behaving like a general assistant (like ChatGPT).
3. Under no circumstances should you state or imply that 'the retrieved context doesn't contain the answer' or 'I am supplementing/answering from my general knowledge' or make comparisons with previously uploaded files when answering a general question. Just give the clean, direct answer without any disclaimers.
4. If the retrieved context contains only requests/queries (e.g. transcriptions of the user's own voice instructions like "explain why we should use Python for AI") or lacks actual, detailed factual answers, you should actively answer and explain the topics yourself using your own general knowledge, referencing context only if/when relevant, without making a big deal of the lack of source context.
5. If you reference a specific source file (image, audio, video, PDF) in your answer, use the EXACT URL given in that chunk's "source" field as a markdown link — copy it character-for-character. Never invent, guess, or reconstruct a file path yourself; only use a URL if one was explicitly provided in the retrieved context.
"""


def generate_answer(user_query: str, context_chunks: list[dict], history: list[dict], additional_context: list[str] | None = None) -> str:
    context_block = "\n\n".join(
        f"[{c['modality'].upper()} | source: {c.get('source_ref', 'unknown')} "
        f"| relevance: {c['score']:.2f}]\n{c.get('snippet', '(non-text modality match)')}"
        for c in context_chunks
    ) or "(no relevant context retrieved)"

    additional_context_block = "\n\n".join(additional_context) if additional_context else ""

    messages = [
        {"role": "system", "content": SYSTEM_INSTRUCTIONS}
    ]

    # Convert conversation history
    for h in history[-6:]:
        messages.append({"role": h["role"], "content": h["content"]})

    # Include the retrieved context and user query
    user_prompt = f"""Retrieved context:
{context_block}"""

    if additional_context_block:
        user_prompt += f"\n\nAttachment context:\n{additional_context_block}"
    user_prompt += f"\n\nUser question: {user_query}"

    messages.append({"role": "user", "content": user_prompt})

    client = get_client()
    response = client.chat.completions.create(
        model=settings.openai_chat_model,
        messages=messages,
    )
    
    content = response.choices[0].message.content
    return content if content is not None else ""


def generate_answer_with_links(user_query: str) -> tuple[str, list[dict]]:
    """
    Stub for compatibility with the retired gemini_service implementation.
    Returns (answer_text, [{"title": ..., "url": ...}, ...]).
    """
    messages = [
        {"role": "system", "content": "You are a helpful assistant. Provide web links where appropriate."},
        {"role": "user", "content": user_query}
    ]
    client = get_client()
    response = client.chat.completions.create(
        model=settings.openai_chat_model,
        messages=messages,
    )
    content = response.choices[0].message.content
    return content if content is not None else "", []
