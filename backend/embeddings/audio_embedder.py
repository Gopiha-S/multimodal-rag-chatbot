"""
CLAP-based audio embedder for the 'audio' FAISS index.
Model: laion/clap-htsat-unfused (512-dim output).
NOTE: your 'audio' FAISS index must be initialized with dim=512 to match.
"""
import numpy as np
import librosa
import torch
from transformers import ClapModel, ClapProcessor

_MODEL_NAME = "laion/clap-htsat-unfused"
_SAMPLE_RATE = 48000  # CLAP's required input rate

_model = None
_processor = None


def _load():
    global _model, _processor
    if _model is None:
        _processor = ClapProcessor.from_pretrained(_MODEL_NAME)
        _model = ClapModel.from_pretrained(_MODEL_NAME)
        _model.eval()
    return _model, _processor


def embed_audio(path: str) -> np.ndarray:
    model, processor = _load()

    # librosa needs ffmpeg on PATH for mp3/m4a/ogg decoding (you already
    # have this installed from gyan.dev per your earlier ffmpeg fix)
    waveform, _ = librosa.load(path, sr=_SAMPLE_RATE, mono=True)

    inputs = processor(audios=waveform, sampling_rate=_SAMPLE_RATE, return_tensors="pt")

    with torch.no_grad():
        outputs = model.get_audio_features(**inputs)

    # transformers v5 defensive handling (same pattern as your image embedder,
    # since ClapModel output shape changed between versions)
    if hasattr(outputs, "pooler_output"):
        vec = outputs.pooler_output
    else:
        vec = outputs

    vec = vec.squeeze().cpu().numpy()
    vec = vec / (np.linalg.norm(vec) + 1e-8)  # normalize for cosine sim
    return vec.astype(np.float32)


def embed_text_for_audio_search(query_text: str) -> np.ndarray:
    """Embed a text query into CLAP's audio space for retrieval."""
    model, processor = _load()
    inputs = processor(text=[query_text], padding="max_length", truncation=True, return_tensors="pt")
    with torch.no_grad():
        features = model.get_text_features(**inputs)

    vec = features.pooler_output if hasattr(features, "pooler_output") else features
    vec = vec.squeeze().cpu().numpy()
    vec = vec / (np.linalg.norm(vec) + 1e-8)
    return vec.astype(np.float32)