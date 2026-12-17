"""
Orchestrates the full pipeline: ingestion -> cleaning -> segmentation ->
tokenization -> stopwords/lemmatization -> TF-IDF -> embeddings ->
sentiment -> keywords -> topics -> similarity.

This is the single place that ties every service together, so routes
stay thin and the exact same logic is used whether the caller is the
"New Analysis" form or a test.

`progress_cb`, if provided, is called with (stage_name, percent_int) at
each stage boundary — used to drive the processing screen (master spec
section 11) without freezing the request thread on typical inputs.
"""
import time
from collections import Counter

from app.schemas import AnalysisConfig
from app.services import preprocessing, segmentation, tokenization, features, embeddings, sentiment, keywords, topics


STAGES = [
    "Ingesting text",
    "Cleaning text",
    "Segmenting text",
    "Tokenizing",
    "Removing stop words",
    "Lemmatizing",
    "Extracting features",
    "Running sentiment analysis",
    "Extracting keywords",
    "Identifying topics",
    "Generating visualizations",
    "Saving results",
]


def run_pipeline(raw_text: str, config: AnalysisConfig, progress_cb=None) -> dict:
    start = time.time()

    def report(stage_idx: int):
        if progress_cb:
            pct = int(round((stage_idx + 1) / len(STAGES) * 100))
            progress_cb(STAGES[stage_idx], pct)

    report(0)  # Ingesting text — caller already has raw_text at this point

    # --- Segmentation happens on lightly-cleaned (HTML-stripped) text so
    # sentence boundaries aren't destroyed by punctuation stripping first.
    html_stripped = preprocessing.strip_html(raw_text) if config.remove_html else raw_text
    report(1)

    raw_segments = segmentation.segment_text(
        html_stripped, mode=config.segmentation_mode, custom_segment_size=config.custom_segment_size
    )
    if not raw_segments:
        raise ValueError("No analyzable text segments were found in the input.")
    report(2)

    processed_segments = []
    all_tokens_per_segment = []
    for seg in raw_segments:
        cleaned = preprocessing.clean_text(
            seg,
            normalize_case=config.normalize_case,
            remove_punctuation=config.remove_punctuation,
            remove_special_chars=config.remove_special_chars,
            remove_html=False,  # already stripped above
        )
        tokens = tokenization.tokenize(cleaned)
        report(3)

        if config.remove_stopwords:
            tokens = preprocessing.remove_stopwords(tokens)
        report(4)

        lemmas = preprocessing.lemmatize_tokens(tokens) if config.lemmatize else list(tokens)
        report(5)

        processed_text = " ".join(lemmas) if lemmas else cleaned
        processed_segments.append(processed_text)
        all_tokens_per_segment.append({"tokens": tokens, "lemmas": lemmas})

    # --- Feature extraction (TF-IDF) ---
    non_empty = [s if s.strip() else "empty" for s in processed_segments]
    vectorizer, matrix = features.build_tfidf(non_empty)
    report(6)

    # --- Sentiment ---
    sentiment_results = []
    if config.analyze_sentiment:
        for seg in raw_segments:
            sentiment_results.append(sentiment.analyze_sentiment(seg))
    else:
        sentiment_results = [{"label": "neutral", "confidence": 0.0, "method": "disabled"}] * len(raw_segments)
    report(7)

    # --- Keywords ---
    keyword_results = []
    if config.analyze_keywords:
        for i, tok in enumerate(all_tokens_per_segment):
            keyword_results.append(
                keywords.extract_segment_keywords(vectorizer, matrix, i, tok["lemmas"] or tok["tokens"])
            )
    else:
        keyword_results = [[] for _ in raw_segments]
    report(8)

    # --- Topics ---
    topic_assignments = []
    topic_terms_all = []
    topic_method = None
    if config.analyze_topics and len(raw_segments) >= 1:
        n_topics = max(1, min(config.topic_count, len(raw_segments)))
        topic_terms_all, doc_topic_norm, topic_method = topics.fit_topics(vectorizer, matrix, n_topics)
        for i in range(len(raw_segments)):
            t_idx, t_prob = topics.dominant_topic_for_row(doc_topic_norm, i)
            label = topics.topic_label(topic_terms_all[t_idx])
            topic_assignments.append({
                "topic_index": t_idx,
                "topic_label": label,
                "probability_score": round(t_prob, 4),
                "top_terms": topic_terms_all[t_idx],
            })
    else:
        topic_assignments = [None] * len(raw_segments)
    report(9)

    # --- Embeddings / similarity ---
    embedding_method = None
    similarity_vectors = None
    if config.use_embeddings or config.analyze_similarity:
        similarity_vectors, embedding_method = embeddings.compute_embeddings(non_empty, tfidf_matrix=matrix)
    report(10)

    # --- Aggregate stats ---
    all_tokens_flat = [t for tok in all_tokens_per_segment for t in tok["tokens"]]
    label_counts = Counter(r["label"] for r in sentiment_results)
    total = max(1, len(sentiment_results))
    positive_pct = round(100 * label_counts.get("positive", 0) / total, 2)
    negative_pct = round(100 * label_counts.get("negative", 0) / total, 2)
    neutral_pct = round(100 * label_counts.get("neutral", 0) / total, 2)
    avg_confidence = round(
        sum(r["confidence"] for r in sentiment_results) / total, 4
    ) if sentiment_results else 0.0
    overall_sentiment = label_counts.most_common(1)[0][0] if label_counts else "neutral"

    report(11)  # Saving results — actual DB write happens in the caller

    elapsed = round(time.time() - start, 3)

    return {
        "raw_segments": raw_segments,
        "processed_segments": processed_segments,
        "tokens_per_segment": all_tokens_per_segment,
        "sentiment_results": sentiment_results,
        "keyword_results": keyword_results,
        "topic_assignments": topic_assignments,
        "topic_terms_all": topic_terms_all,
        "topic_method": topic_method,
        "vectorizer": vectorizer,
        "tfidf_matrix": matrix,
        "similarity_vectors": similarity_vectors,
        "embedding_method": embedding_method,
        "stats": {
            "total_words": len(raw_text.split()),
            "total_segments": len(raw_segments),
            "total_tokens": len(all_tokens_flat),
            "unique_tokens": len(set(t.lower() for t in all_tokens_flat)),
            "positive_pct": positive_pct,
            "negative_pct": negative_pct,
            "neutral_pct": neutral_pct,
            "avg_confidence": avg_confidence,
            "overall_sentiment": overall_sentiment,
            "processing_time_seconds": elapsed,
            "sentiment_method": sentiment_results[0]["method"] if sentiment_results else None,
        },
    }
