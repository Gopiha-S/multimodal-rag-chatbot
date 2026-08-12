"""
Standalone InternVideo2 embedding microservice.

Runs separately from the main backend (see Dockerfile in this folder)
because InternVideo2 needs its own CUDA + decord + ffmpeg environment
that frequently conflicts with the main backend's dependencies,
especially on Windows dev machines.

NOTE: this file shows the integration shape (endpoints, frame sampling,
request/response contract). You must plug in the actual InternVideo2
checkpoint loading and forward pass per the OpenGVLab repo instructions:
https://github.com/OpenGVLab/InternVideo

Steps to complete:
1. `git clone https://github.com/OpenGVLab/InternVideo`
2. Download the InternVideo2 checkpoint (stage2 or CLIP-variant, per their docs)
3. Replace the `load_internvideo2_model()` and `run_video_encoder()` /
   `run_text_encoder()` stubs below with their actual model loading and
   inference calls.
"""
import io
import tempfile
import numpy as np
from fastapi import FastAPI, UploadFile, File
from pydantic import BaseModel

app = FastAPI(title="InternVideo2 Embedding Service")

NUM_FRAMES = 8
EMBED_DIM = 768  # match this to the actual checkpoint's output dimension

_model = None


def load_internvideo2_model():
    """
    Placeholder — replace with actual InternVideo2 model loading, e.g.:

        from internvideo2 import build_model, load_checkpoint
        model = build_model(config)
        load_checkpoint(model, "path/to/checkpoint.pth")
        model.eval().cuda()
        return model
    """
    global _model
    if _model is None:
        # raise NotImplementedError(
        #     "Plug in real InternVideo2 model loading here per OpenGVLab docs"
        # )
        _model = "stub"  # remove once real model is wired in
    return _model


def sample_frames(video_path: str, num_frames: int = NUM_FRAMES) -> np.ndarray:
    """Uniformly sample frames from the video using decord."""
    import decord

    vr = decord.VideoReader(video_path)
    indices = np.linspace(0, len(vr) - 1, num_frames).astype(int)
    frames = vr.get_batch(indices).asnumpy()  # (num_frames, H, W, 3)
    return frames


def run_video_encoder(frames: np.ndarray) -> np.ndarray:
    """
    Placeholder forward pass. Replace with InternVideo2's actual video
    encoder call, e.g.:

        model = load_internvideo2_model()
        tensor = preprocess(frames)  # per their transforms
        with torch.no_grad():
            embedding = model.encode_video(tensor)
        return embedding.cpu().numpy().flatten()
    """
    load_internvideo2_model()
    rng = np.random.default_rng(abs(hash(frames.tobytes())) % (2**32))
    return rng.standard_normal(EMBED_DIM).astype(np.float32)


def run_text_encoder(text: str) -> np.ndarray:
    """Placeholder — replace with InternVideo2's text tower forward pass."""
    load_internvideo2_model()
    rng = np.random.default_rng(abs(hash(text)) % (2**32))
    return rng.standard_normal(EMBED_DIM).astype(np.float32)


class TextEmbedRequest(BaseModel):
    text: str


@app.post("/embed_video")
async def embed_video(file: UploadFile = File(...)):
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    frames = sample_frames(tmp_path)
    embedding = run_video_encoder(frames)
    return {"embedding": embedding.tolist()}


@app.post("/embed_text")
async def embed_text(req: TextEmbedRequest):
    embedding = run_text_encoder(req.text)
    return {"embedding": embedding.tolist()}


@app.get("/health")
def health():
    return {"status": "ok"}
