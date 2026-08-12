"""
FAISS vector store manager.

Design decision: each modality (image/audio/video/text) has its OWN FAISS
index rather than one shared index. This is because SigLIP, CLAP,
InternVideo2, and the text embedder each produce vectors in different,
mutually incompatible embedding spaces — cosine similarity between a
SigLIP image vector and a CLAP audio vector means nothing. At query time
we search each modality's index separately (using that modality's own
text-tower for the query) and merge/rerank the results afterward.
See services/retrieval_service.py for the merge step.
"""
import faiss
import numpy as np
import pickle
import threading
from pathlib import Path
from config import settings

MODALITIES = ["image", "audio", "video", "text"]

_lock = threading.Lock()


class ModalityIndex:
    def __init__(self, modality: str):
        assert modality in MODALITIES
        self.modality = modality
        self.dim = settings.embedding_dims[modality]
        self.index_path = settings.faiss_dir / f"{modality}.index"
        self.meta_path = settings.faiss_dir / f"{modality}.meta.pkl"
        self.index = self._load_or_create_index()
        self.id_to_meta = self._load_meta()

    def _load_or_create_index(self):
        if self.index_path.exists():
            return faiss.read_index(str(self.index_path))
        # IndexFlatIP over normalized vectors == cosine similarity search
        return faiss.IndexIDMap(faiss.IndexFlatIP(self.dim))

    def _load_meta(self) -> dict:
        if self.meta_path.exists():
            with open(self.meta_path, "rb") as f:
                return pickle.load(f)
        return {}

    def _persist(self):
        faiss.write_index(self.index, str(self.index_path))
        with open(self.meta_path, "wb") as f:
            pickle.dump(self.id_to_meta, f)

    def add(self, vector: np.ndarray, record_id: int, metadata: dict):
        with _lock:
            vec = vector.astype(np.float32).reshape(1, -1)
            self.index.add_with_ids(vec, np.array([record_id], dtype=np.int64))
            self.id_to_meta[record_id] = metadata
            self._persist()

    def search(self, query_vector: np.ndarray, top_k: int = 5) -> list[dict]:
        if self.index.ntotal == 0:
            return []
        vec = query_vector.astype(np.float32).reshape(1, -1)
        scores, ids = self.index.search(vec, min(top_k, self.index.ntotal))
        results = []
        for score, rid in zip(scores[0], ids[0]):
            if rid == -1:
                continue
            meta = self.id_to_meta.get(int(rid), {})
            results.append({"score": float(score), "id": int(rid), **meta})
        return results


_indices: dict[str, ModalityIndex] = {}


def get_index(modality: str) -> ModalityIndex:
    if modality not in _indices:
        _indices[modality] = ModalityIndex(modality)
    return _indices[modality]
