"""
Real TF-IDF feature extraction via scikit-learn. Returns the fitted
vectorizer plus the sparse matrix so downstream services (keywords,
topics, similarity fallback) can reuse the same feature space.
"""
from sklearn.feature_extraction.text import TfidfVectorizer


def build_tfidf(segments: list[str], max_features: int = 2000):
    """
    segments: list of already-cleaned segment strings (one per segment).
    Returns (vectorizer, matrix). Raises if segments is empty.
    """
    if not segments:
        raise ValueError("Cannot build TF-IDF features from zero segments.")

    # min_df=1 so this still works for very short single-paragraph inputs.
    vectorizer = TfidfVectorizer(
        max_features=max_features,
        ngram_range=(1, 2),
        min_df=1,
        max_df=0.95 if len(segments) > 1 else 1.0,
    )
    matrix = vectorizer.fit_transform(segments)
    return vectorizer, matrix


def top_terms_for_row(vectorizer, matrix, row_index: int, top_n: int = 10) -> list[tuple[str, float]]:
    """Top scoring TF-IDF terms for a single segment (matrix row)."""
    feature_names = vectorizer.get_feature_names_out()
    row = matrix[row_index].toarray().ravel()
    top_idx = row.argsort()[::-1][:top_n]
    return [(feature_names[i], float(row[i])) for i in top_idx if row[i] > 0]


def top_terms_overall(vectorizer, matrix, top_n: int = 20) -> list[tuple[str, float]]:
    """Top terms across the whole dataset, ranked by summed TF-IDF weight."""
    feature_names = vectorizer.get_feature_names_out()
    summed = matrix.sum(axis=0).A1
    top_idx = summed.argsort()[::-1][:top_n]
    return [(feature_names[i], float(summed[i])) for i in top_idx if summed[i] > 0]
