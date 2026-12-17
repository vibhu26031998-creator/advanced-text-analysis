"""
Segment-level sentiment analysis.

Primary: a Hugging Face transformers sentiment-analysis pipeline
(MODEL_NAME, default distilbert-base-uncased-finetuned-sst-2-english).
Fallback: NLTK's VADER lexicon-based analyzer, which needs no model
download and works fully offline.

Every score returned here comes from real inference over the actual
segment text — nothing is randomly generated (see master spec rule #17
and #45). Whichever method actually ran is recorded on every result so
the UI can disclose it (rule #46).
"""
from app.config import settings

_pipeline = None
_pipeline_load_attempted = False
_vader = None


def _get_transformer_pipeline():
    global _pipeline, _pipeline_load_attempted
    if _pipeline_load_attempted:
        return _pipeline
    _pipeline_load_attempted = True
    try:
        from transformers import pipeline
        _pipeline = pipeline(
            "sentiment-analysis",
            model=settings.model_name,
            tokenizer=settings.model_name,
            truncation=True,
        )
    except Exception:
        _pipeline = None
    return _pipeline


def _get_vader():
    global _vader
    if _vader is not None:
        return _vader
    import nltk
    try:
        nltk.data.find("sentiment/vader_lexicon.zip")
    except LookupError:
        try:
            nltk.download("vader_lexicon", quiet=True)
        except Exception:
            pass
    from nltk.sentiment import SentimentIntensityAnalyzer
    _vader = SentimentIntensityAnalyzer()
    return _vader


def analyze_sentiment(text: str) -> dict:
    """Returns {"label": "positive"|"negative"|"neutral", "confidence": float, "method": str}"""
    text = (text or "").strip()
    if not text:
        return {"label": "neutral", "confidence": 0.0, "method": "empty-input"}

    model = _get_transformer_pipeline()
    if model is not None:
        try:
            result = model(text[:512])[0]  # truncate defensively; pipeline also truncates
            raw_label = result["label"].lower()
            label = "positive" if "pos" in raw_label else (
                "negative" if "neg" in raw_label else "neutral"
            )
            return {
                "label": label,
                "confidence": round(float(result["score"]), 4),
                "method": f"transformer:{settings.model_name}",
            }
        except Exception:
            pass  # fall through to VADER

    analyzer = _get_vader()
    scores = analyzer.polarity_scores(text)
    compound = scores["compound"]
    if compound >= 0.05:
        label = "positive"
        confidence = min(1.0, 0.5 + compound / 2)
    elif compound <= -0.05:
        label = "negative"
        confidence = min(1.0, 0.5 + abs(compound) / 2)
    else:
        label = "neutral"
        confidence = 1.0 - abs(compound)

    return {"label": label, "confidence": round(float(confidence), 4), "method": "vader-fallback"}
