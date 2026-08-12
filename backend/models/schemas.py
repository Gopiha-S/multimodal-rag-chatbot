from pydantic import BaseModel
from typing import Optional, List, Literal


class ChatRequest(BaseModel):
    conversation_id: str
    message: str
    model: Optional[str] = "gemini"
    # Optional attachment references — populated after /upload or /link calls
    attachment_ids: Optional[List[str]] = None


class RetrievedChunk(BaseModel):
    modality: Literal["image", "audio", "video", "text"]
    source_ref: str          # file path, url, or id
    score: float
    snippet: Optional[str] = None  # for text/pdf/link content


class ChatResponse(BaseModel):
    answer: str
    sources: List[RetrievedChunk] = []
    image_url: Optional[str] = None
    pdf_url: Optional[str] = None
    audio_url: Optional[str] = None
    links: List[dict] = []  # populated for "give me a link about X" requests  # populated when the message triggers image generation


class UploadResponse(BaseModel):
    attachment_id: str
    modality: Literal["image", "audio", "video", "pdf"]
    filename: str
    file_url: str
    status: str


class LinkExtractRequest(BaseModel):
    url: str


class LinkExtractResponse(BaseModel):
    attachment_id: str
    url: str
    title: str
    snippet: str
    status: str


class ImageGenRequest(BaseModel):
    conversation_id: str
    prompt: str


class ImageGenResponse(BaseModel):
    attachment_id: str
    image_url: str
    prompt: str
    status: str


class VoiceUploadResponse(BaseModel):
    attachment_id: str
    filename: str
    audio_url: str
    transcript: str
    status: str


class PDFGenRequest(BaseModel):
    conversation_id: str
    prompt: str


class PDFGenResponse(BaseModel):
    attachment_id: str
    pdf_url: str
    prompt: str
    status: str


# --- Added by user for conversation-list sidebar feature ---
class ConversationSummary(BaseModel):
    conversation_id: str
    last_updated: float
    last_message: Optional[str] = None


class MessageModel(BaseModel):
    role: str
    content: str
    created_at: float
    image_url: Optional[str] = None
    pdf_url: Optional[str] = None
    audio_url: Optional[str] = None


class DeleteConversationResponse(BaseModel):
    conversation_id: str
    status: str