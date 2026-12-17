"""
Prepares JSON-serializable chart data from a Dataset's real, persisted
segments. The frontend (Chart.js) renders these directly — no chart here
is pre-baked; every value is aggregated from actual segment records.
"""
from collections import Counter, defaultdict


def sentiment_distribution(segments) -> dict:
    counts = Counter(s.sentiment.label for s in segments if s.sentiment)
    return {"labels": list(counts.keys()), "values": list(counts.values())}


def sentiment_by_segment(segments) -> dict:
    return {
        "labels": [f"Seg {s.segment_index + 1}" for s in segments],
        "confidence": [round(s.sentiment.confidence, 3) if s.sentiment else 0 for s in segments],
        "sentiment": [s.sentiment.label if s.sentiment else "neutral" for s in segments],
    }


def word_frequencies(segments, top_n: int = 60) -> dict:
    """Used to render a client-side word cloud (size = frequency)."""
    import json as _json
    freq = Counter()
    for s in segments:
        for t in _json.loads(s.lemmas_json or "[]"):
            if len(t) > 2:
                freq[t.lower()] += 1
    top = freq.most_common(top_n)
    return {"words": [w for w, _ in top], "weights": [c for _, c in top]}


def topic_distribution(segments) -> dict:
    counts = Counter()
    for s in segments:
        if s.topics:
            counts[s.topics[0].topic_label] += 1
    return {"labels": list(counts.keys()), "values": list(counts.values())}


def topic_trend(segments) -> dict:
    """Cumulative share of each topic as we move through the document, segment by segment."""
    running = defaultdict(int)
    labels = []
    series = defaultdict(list)
    all_topics = sorted({s.topics[0].topic_label for s in segments if s.topics})
    for s in segments:
        labels.append(f"Seg {s.segment_index + 1}")
        if s.topics:
            running[s.topics[0].topic_label] += 1
        total_so_far = sum(running.values()) or 1
        for t in all_topics:
            series[t].append(round(100 * running.get(t, 0) / total_so_far, 1))
    return {"labels": labels, "series": {k: v for k, v in series.items()}}


def keyword_relevance(segments, top_n: int = 20) -> dict:
    agg = defaultdict(float)
    for s in segments:
        for kw in s.keywords:
            agg[kw.keyword] += kw.relevance_score
    top = sorted(agg.items(), key=lambda x: x[1], reverse=True)[:top_n]
    return {"labels": [k for k, _ in top], "values": [round(v, 3) for _, v in top]}


def segment_length_distribution(segments) -> dict:
    return {
        "labels": [f"Seg {s.segment_index + 1}" for s in segments],
        "values": [s.token_count for s in segments],
    }
