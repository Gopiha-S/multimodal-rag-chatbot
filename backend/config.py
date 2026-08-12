"""
Central configuration for the multimodal RAG chatbot backend.
Reads from environment variables (.env file) via pydantic-settings.
"""
from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # --- API keys ---
    gemini_api_key: str = ""
    huggingface_api_key: str = ""
    openai_api_key: str = ""
    sarvam_api_key: str = ""
    openai_chat_model: str = "gpt-4o-mini"
    openai_whisper_model: str = "whisper-1"

    # --- Model checkpoints ---
    siglip_model_name: str = "google/siglip-base-patch16-224"
    clap_model_name: str = "laion/clap-htsat-unfused"
    # Text embedding via Gemini's embedding API (gemini-embedding-001),
    # same as the Talent Signal project. Outputs 3072-dim vectors.
    gemini_embedding_model: str = "gemini-embedding-001"

    # --- Hugging Face image generation ---
    # Using the official huggingface_hub InferenceClient with provider="auto"
    # (see services/image_gen_service.py) rather than a fixed URL, since HF
    # has moved/retired direct inference endpoints twice in 2026 already.
    # Z-Image-Turbo (Tongyi-MAI / Alibaba) — fast (8-step), photorealistic,
    # ranked #1 among open-source models on the Artificial Analysis
    # Text-to-Image leaderboard as of early 2026.
    hf_image_model: str = "Tongyi-MAI/Z-Image-Turbo"
    # No longer used directly (kept for backward-compat with existing
    # .env files) — routing is now handled by huggingface_hub's client.
    hf_inference_url: str = "https://router.huggingface.co/hf-inference/models"

    # --- InternVideo2 microservice ---
    # This runs as a separate Docker container (see internvideo2-service/)
    # because it needs its own CUDA + decord + ffmpeg environment.
    internvideo2_service_url: str = "http://localhost:9001"

    # --- Gemini generation model ---
    # NOTE: Google has retired Gemini models rapidly through 2026 —
    # gemini-2.0-flash (retired ~March/June 2026) and gemini-2.5-flash
    # (blocked for new users as of July 2026) both stopped working during
    # this project's development. As of July 29, 2026 the current GA
    # models are gemini-3.6-flash and gemini-3.5-flash-lite (released
    # July 21, 2026). Using flash-lite here since it has historically had
    # the most generous free-tier quota. If this breaks again, check
    # https://ai.google.dev/gemini-api/docs/models for the current list
    # and override via GEMINI_CHAT_MODEL / GEMINI_PDF_MODEL in .env —
    # no code changes needed.
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_pdf_model: str = "gemini-3.5-flash-lite"

    # --- Storage paths ---
    base_dir: Path = Path(__file__).resolve().parent.parent
    data_dir: Path = base_dir / "data"
    faiss_dir: Path = data_dir / "faiss_indices"
    uploads_dir: Path = data_dir / "uploads"
    generated_dir: Path = data_dir / "generated"
    metadata_db_path: str = str(data_dir / "metadata.sqlite3")

    # --- PostgreSQL ---
    # Replaces SQLite metadata store. Override via POSTGRES_URL in .env.
    postgres_url: str = "postgresql://postgres:postgres@localhost:5432/multimodal_mind"

    # Base URL the backend serves static files from. Used to build absolute
    # links to generated images / uploaded audio for the frontend.
    public_base_url: str = "http://localhost:8000"

    # --- Retrieval ---
    top_k_per_modality: int = 5
    embedding_dims: dict = {
        "image": 768,   # SigLIP base
        "audio": 512,   # CLAP htsat-unfused
        "video": 768,   # InternVideo2 (adjust to actual checkpoint output dim)
        "text": 3072,   # gemini-embedding-001 (was 384 for MiniLM)
    }

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()

# Ensure storage directories exist at import time
settings.faiss_dir.mkdir(parents=True, exist_ok=True)
settings.uploads_dir.mkdir(parents=True, exist_ok=True)
settings.generated_dir.mkdir(parents=True, exist_ok=True)