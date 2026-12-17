"""
Topic modeling over the dataset's TF-IDF matrix. Uses NMF by default
(fast, deterministic, works well on short documents); falls back to
LatentDirichletAllocation if NMF fails to converge for some reason.

Topic labels are always derived from the model's own top terms for that
component — never a static/hard-coded name (master spec rule #19).
"""
import numpy as np
from sklearn.decomposition import NMF, LatentDirichletAllocation


def fit_topics(vectorizer, matrix, n_topics: int, n_top_terms: int = 6, random_state: int = 42):
    """
    Returns:
      topic_terms: list[list[(term, weight)]] — top terms per topic
      doc_topic: np.ndarray (n_segments, n_topics) — probability-like weights
      method: str
    """
    n_segments = matrix.shape[0]
    n_topics = max(1, min(n_topics, n_segments))
    feature_names = vectorizer.get_feature_names_out()
    method = "nmf"

    try:
        model = NMF(n_components=n_topics, init="nndsvda", random_state=random_state, max_iter=400)
        doc_topic = model.fit_transform(matrix)
        components = model.components_
    except Exception:
        method = "lda"
        model = LatentDirichletAllocation(n_components=n_topics, random_state=random_state, max_iter=25)
        doc_topic = model.fit_transform(matrix)
        components = model.components_

    # Normalize doc_topic rows into pseudo-probabilities.
    row_sums = doc_topic.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1.0
    doc_topic_norm = doc_topic / row_sums

    topic_terms = []
    for comp in components:
        top_idx = comp.argsort()[::-1][:n_top_terms]
        topic_terms.append([(feature_names[i], float(comp[i])) for i in top_idx if comp[i] > 0])

    return topic_terms, doc_topic_norm, method


def topic_label(top_terms: list[tuple[str, float]], max_terms: int = 3) -> str:
    """Human-readable label built from a topic's actual top terms."""
    words = [t for t, _ in top_terms[:max_terms]]
    return " / ".join(words) if words else "Uncategorized"


def dominant_topic_for_row(doc_topic_norm: np.ndarray, row_index: int) -> tuple[int, float]:
    row = doc_topic_norm[row_index]
    idx = int(row.argmax())
    return idx, float(row[idx])
