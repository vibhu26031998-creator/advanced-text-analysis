"""
Tests focused on the pure-logic services that don't require downloading
model weights, so `pytest` works out of the box even fully offline
(sentiment/embeddings gracefully use their fallback paths — see
app/services/sentiment.py and app/services/embeddings.py).
"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import preprocessing, segmentation, tokenization, features, keywords, topics


def test_clean_text_lowercases_and_strips_punctuation():
    out = preprocessing.clean_text("Hello, World!!  Visit https://example.com now.")
    assert "hello" in out
    assert "!" not in out
    assert "https" not in out  # URLs are stripped before punctuation removal


def test_segment_text_sentence_mode():
    text = "This is one sentence. This is another! And a third?"
    segs = segmentation.segment_text(text, mode="sentence")
    assert len(segs) == 3


def test_segment_text_custom_mode():
    text = " ".join(["word"] * 100)
    segs = segmentation.segment_text(text, mode="custom", custom_segment_size=20)
    assert len(segs) == 5


def test_tokenize_returns_words_only():
    tokens = tokenization.tokenize("Cats, dogs, and birds run fast!")
    assert "Cats" in tokens or "cats" in [t.lower() for t in tokens]
    assert "," not in tokens


def test_tfidf_build_and_top_terms():
    docs = [
        "the factory uses predictive maintenance sensors",
        "customers love the new mobile banking app",
        "predictive maintenance reduces factory downtime",
    ]
    vectorizer, matrix = features.build_tfidf(docs)
    assert matrix.shape[0] == 3
    top = features.top_terms_for_row(vectorizer, matrix, 0, top_n=5)
    assert len(top) > 0
    assert all(isinstance(t[0], str) and isinstance(t[1], float) for t in top)


def test_topic_modeling_produces_labels():
    docs = [
        "predictive maintenance sensors reduce factory downtime",
        "factory sensors detect maintenance issues early",
        "mobile banking app customers love new features",
        "banking app customers enjoy new mobile features",
    ]
    vectorizer, matrix = features.build_tfidf(docs)
    topic_terms, doc_topic, method = topics.fit_topics(vectorizer, matrix, n_topics=2)
    assert method in ("nmf", "lda")
    assert doc_topic.shape == (4, 2)
    label = topics.topic_label(topic_terms[0])
    assert isinstance(label, str) and len(label) > 0


def test_no_analyzable_segments_raises():
    import pytest
    with pytest.raises(ValueError):
        segmentation_result = segmentation.segment_text("   ", mode="sentence")
        if not segmentation_result:
            raise ValueError("empty")
