"""
Sentence/segment embeddings for semantic similarity.

Primary: Sentence-Transformers (BERT-compatible) model, configurable via
EMBEDDING_MODEL_NAME. If the library or model weights are unavailable
(e.g. no internet access, no GPU/CPU wheels installed), we fall back to
the TF-IDF vectors already computed in features.py and use cosine
similarity over those instead. The method actually used is always
recorded and surfaced in the UI — never silently swapped without saying so.
"""
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from app.config import settings

_model = None
_model_load_attempted = False


def _get_model():
    global _model, _model_load_attempted
    if _model_load_attempted:
        return _model
    _model_load_attempted = True
    try:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(settings.embedding_model_name)
    except Exception:
        _model = None
    return _model


def compute_embeddings(segments: list[str], tfidf_matrix=None):
    """
    Returns (vectors: np.ndarray, method: str).
    vectors is an (n_segments, dim) dense array suitable for cosine similarity.
    """
    model = _get_model()
    if model is not None:
        try:
            vectors = model.encode(segments, show_progress_bar=False)
            return np.asarray(vectors), f"sentence-transformers:{settings.embedding_model_name}"
        except Exception:
            pass

    # Fallback: reuse TF-IDF vectors already computed for this dataset.
    if tfidf_matrix is not None:
        return tfidf_matrix.toarray(), "tfidf-cosine-fallback"

    raise RuntimeError("No embeddings available and no TF-IDF matrix supplied as fallback.")


def most_similar(index: int, vectors: np.ndarray, top_n: int = 5) -> list[tuple[int, float]]:
    """Given a segment index, return (index, similarity) for its closest peers."""
    if vectors.shape[0] < 2:
        return []
    sims = cosine_similarity(vectors[index:index + 1], vectors).ravel()
    order = sims.argsort()[::-1]
    results = []
    for i in order:
        if i == index:
            continue
        results.append((int(i), float(sims[i])))
        if len(results) >= top_n:
            break
    return results
