"""
Entry point. Run from INSIDE the backend/ folder with:
    uvicorn main:app --reload --port 8000
# Force reload
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from database.metadata_store import init_db
from routes import chat, upload, link, image_gen, voice, pdf_generation
from config import settings

app = FastAPI(title="Multimodal RAG Chatbot", version="1.0.0")

# Allow the Next.js/React frontend (ports 3000 and 3001) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(upload.router)
app.include_router(link.router)
app.include_router(image_gen.router)
app.include_router(voice.router)
app.include_router(pdf_generation.router)

from fastapi.responses import FileResponse
from fastapi import HTTPException

# Fallback route for legacy /files/<filename> requests that were saved without a prefix
@app.get("/files/{filename}")
def get_legacy_file(filename: str):
    # Check if the file exists in the generated directory
    gen_path = settings.generated_dir / filename
    if gen_path.exists():
        return FileResponse(gen_path)
    
    # Check if the file exists in the uploads directory
    up_path = settings.uploads_dir / filename
    if up_path.exists():
        return FileResponse(up_path)
        
    raise HTTPException(status_code=404, detail="File not found")

# Serve generated images (and uploaded files, if you want to preview them)
# at /files/... — e.g. /files/generated/<uuid>.png
app.mount("/files", StaticFiles(directory=str(settings.data_dir)), name="files")


@app.on_event("startup")
def startup():
    init_db()


@app.get("/health")
def health():
    return {"status": "ok"}
