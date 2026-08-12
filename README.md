<<<<<<< HEAD
# Multimodal RAG Chatbot

Cross-modal retrieval-augmented chatbot supporting image, audio, video, PDF,
and web-link inputs, with Gemini for both PDF understanding and final
answer generation.

## Important correction from the original request

- **CLIP (OpenAI) does not support audio** — it's an image-text model only.
  For audio embedding this project uses **CLAP** (Contrastive
  Language-Audio Pretraining), which is the audio equivalent of CLIP.
- "InternVideoZ" is assumed to mean **InternVideo2** (OpenGVLab). If you
  meant a different model, swap it in `internvideo2-service/app.py`.

## Architecture

- **Image embedding:** SigLIP (`google/siglip-base-patch16-224`)
- **Audio embedding:** CLAP (`laion/clap-htsat-unfused`)
- **Video embedding:** InternVideo2, run as its own Docker microservice
  (GPU + decord/ffmpeg dependencies kept isolated from the main backend)
- **PDF extraction:** Gemini API (native document understanding)
- **Link extraction:** httpx + BeautifulSoup, extracted text embedded
  the same way as PDF text
- **Text embedding (PDF/link content):** sentence-transformers MiniLM
- **Vector store:** FAISS — one index PER modality (see note below)
- **Generation:** Gemini, grounded on merged retrieved context

### Why one FAISS index per modality?

SigLIP, CLAP, InternVideo2, and MiniLM each produce embeddings in their
own incompatible vector spaces. A SigLIP image vector and a CLAP audio
vector are not comparable by cosine similarity. So each modality gets
its own FAISS index; at query time we embed the text query separately
with each modality's own text tower, search each index, normalize
scores per-modality, then merge and rerank before passing to Gemini.
See `backend/services/retrieval_service.py`.

## Project structure

```
multimodal-rag-chatbot/
├── backend/                      FastAPI app
│   ├── main.py                   App entrypoint
│   ├── config.py                 Settings (env vars, model names, dims)
│   ├── database/
│   │   ├── vector_store.py       FAISS index manager (per modality)
│   │   └── metadata_store.py     SQLite metadata (attachments, messages)
│   ├── embeddings/
│   │   ├── image_embedder.py     SigLIP
│   │   ├── audio_embedder.py     CLAP
│   │   ├── video_embedder.py     Calls InternVideo2 microservice
│   │   └── text_embedder.py      sentence-transformers (PDF/link text)
│   ├── services/
│   │   ├── pdf_service.py        Gemini PDF text extraction
│   │   ├── link_service.py       URL scraping + cleanup
│   │   ├── gemini_service.py     Final answer generation
│   │   └── retrieval_service.py  Cross-modal search + merge
│   ├── routes/
│   │   ├── chat.py               POST /chat
│   │   ├── upload.py             POST /upload (image/audio/video/pdf)
│   │   └── link.py               POST /link/extract
│   └── models/schemas.py         Pydantic request/response models
├── internvideo2-service/         Separate GPU microservice
│   ├── app.py                    Video embedding API (plug in real model)
│   └── Dockerfile
├── frontend/components/
│   ├── ChatInput.tsx             Message bar: text, file attach, link paste
│   └── LinkPreviewCard.tsx       Inline link preview
└── docker-compose.yml
```

## Setup

### 1. Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env         # then fill in GEMINI_API_KEY
uvicorn main:app --reload --port 8000
```

> Note: run uvicorn from the `backend/` folder as shown, or from the repo
> root as `uvicorn backend.main:app --reload --port 8000` — just make sure
> your working directory matches how the `backend.` imports resolve.

### 2. InternVideo2 microservice

This needs GPU + decord/ffmpeg, best run via Docker (native Windows setup
for decord is painful):

```bash
cd internvideo2-service
docker build -t internvideo2-service .
docker run --gpus all -p 9001:9001 internvideo2-service
```

Before this is production-ready, clone the actual InternVideo2 repo and
wire in real checkpoint loading — `app.py` currently has clearly marked
placeholder stubs (`load_internvideo2_model`, `run_video_encoder`,
`run_text_encoder`) that return random vectors so the rest of the
pipeline is testable end-to-end before the real model is plugged in.

### 3. Frontend

Point `NEXT_PUBLIC_API_BASE_URL` at your backend (absolute URL, since
frontend and backend run on different ports):

```
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Drop `ChatInput.tsx` and `LinkPreviewCard.tsx` into your existing
Next.js/React chat UI and wire `onSend` to your message-sending logic,
which should POST to `/chat` with the `attachment_ids` collected from
uploads/link extraction.

### 4. Or run everything via Docker Compose

```bash
docker-compose up --build
```

## API summary

| Endpoint         | Method | Purpose                                    |
|-------------------|--------|---------------------------------------------|
| `/chat`           | POST   | Send message, get retrieval-grounded answer |
| `/upload`         | POST   | Upload image/audio/video/PDF attachment     |
| `/link/extract`   | POST   | Extract + index a pasted URL                |
| `/health`         | GET    | Health check                                |

## Known gaps to fill in before production

1. **InternVideo2 is stubbed** — you must clone OpenGVLab's repo, download
   a checkpoint, and replace the placeholder functions in
   `internvideo2-service/app.py`.
2. **`embedding_dims` in `config.py`** must match your actual InternVideo2
   checkpoint's output dimension — adjust once the real model is wired in.
3. **Auth** isn't implemented — add an API key/JWT check before exposing
   this publicly.
4. **Metadata store** uses SQLite for simplicity; swap for Postgres +
   async SQLAlchemy (matching your Talent Signal setup) for concurrent
   multi-user load.
=======
# multimodal-rag-chatbot
>>>>>>> 8576ccdcaa52582b32eb10a1a6d218011845a329
