import csv
import io
import json

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_user
from app.models import User, Dataset, Segment
from app.services import visualization

router = APIRouter(prefix="/api")


def _get_owned_dataset(dataset_id: int, db: Session, user: User) -> Dataset:
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.uploaded_by_id == user.id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return dataset


@router.get("/analysis/{dataset_id}/segments")
def list_segments(
    dataset_id: int,
    search: str = Query(""),
    sentiment: str = Query(""),
    topic: str = Query(""),
    sort_by: str = Query("segment_index"),
    sort_dir: str = Query("asc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=5, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    dataset = _get_owned_dataset(dataset_id, db, user)
    q = db.query(Segment).filter(Segment.dataset_id == dataset.id)

    segments = q.order_by(Segment.segment_index.asc()).all()

    def matches(seg: Segment) -> bool:
        if search and search.lower() not in seg.original_text.lower():
            return False
        if sentiment and (not seg.sentiment or seg.sentiment.label != sentiment):
            return False
        if topic and (not seg.topics or seg.topics[0].topic_label != topic):
            return False
        return True

    filtered = [s for s in segments if matches(s)]

    sort_key_fn = {
        "segment_index": lambda s: s.segment_index,
        "token_count": lambda s: s.token_count,
        "sentiment": lambda s: s.sentiment.label if s.sentiment else "",
        "confidence": lambda s: s.sentiment.confidence if s.sentiment else 0,
    }.get(sort_by, lambda s: s.segment_index)
    filtered.sort(key=sort_key_fn, reverse=(sort_dir == "desc"))

    total = len(filtered)
    start = (page - 1) * page_size
    page_items = filtered[start:start + page_size]

    def serialize(seg: Segment):
        return {
            "id": seg.id,
            "segment_index": seg.segment_index,
            "text": seg.original_text,
            "token_count": seg.token_count,
            "sentiment": seg.sentiment.label if seg.sentiment else None,
            "confidence": round(seg.sentiment.confidence, 3) if seg.sentiment else None,
            "topic": seg.topics[0].topic_label if seg.topics else None,
            "keywords": [k.keyword for k in seg.keywords[:5]],
        }

    return JSONResponse({
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [serialize(s) for s in page_items],
    })


@router.get("/analysis/{dataset_id}/segments/{segment_id}")
def segment_detail(
    dataset_id: int, segment_id: int,
    db: Session = Depends(get_db), user: User = Depends(require_user),
):
    dataset = _get_owned_dataset(dataset_id, db, user)
    seg = db.query(Segment).filter(Segment.id == segment_id, Segment.dataset_id == dataset.id).first()
    if not seg:
        raise HTTPException(status_code=404, detail="Segment not found.")

    all_segments = db.query(Segment).filter(Segment.dataset_id == dataset.id).order_by(Segment.segment_index).all()
    similar = _compute_similar(dataset, all_segments, seg, top_n=5)

    return JSONResponse({
        "id": seg.id,
        "segment_index": seg.segment_index,
        "original_text": seg.original_text,
        "processed_text": seg.processed_text,
        "tokens": json.loads(seg.tokens_json),
        "lemmas": json.loads(seg.lemmas_json),
        "token_count": seg.token_count,
        "top_tfidf_terms": json.loads(seg.top_tfidf_terms_json or "[]"),
        "sentiment": {"label": seg.sentiment.label, "confidence": seg.sentiment.confidence, "method": seg.sentiment.method} if seg.sentiment else None,
        "keywords": [{"keyword": k.keyword, "relevance_score": k.relevance_score, "frequency": k.frequency} for k in seg.keywords],
        "topic": {
            "label": seg.topics[0].topic_label,
            "probability": seg.topics[0].probability_score,
            "top_terms": json.loads(seg.topics[0].top_terms_json or "[]"),
        } if seg.topics else None,
        "similar_segments": similar,
    })


def _compute_similar(dataset: Dataset, all_segments: list[Segment], target: Segment, top_n: int = 5):
    """Recomputes TF-IDF over the stored processed_text so we can serve
    similarity lookups cheaply without holding embeddings in memory
    between requests."""
    from app.services.features import build_tfidf
    from sklearn.metrics.pairwise import cosine_similarity

    texts = [s.processed_text or "empty" for s in all_segments]
    if len(texts) < 2:
        return []
    try:
        _, matrix = build_tfidf(texts)
    except Exception:
        return []

    idx = next((i for i, s in enumerate(all_segments) if s.id == target.id), None)
    if idx is None:
        return []

    sims = cosine_similarity(matrix[idx:idx + 1], matrix).ravel()
    order = sims.argsort()[::-1]
    results = []
    for i in order:
        if all_segments[i].id == target.id:
            continue
        results.append({
            "segment_id": all_segments[i].id,
            "segment_index": all_segments[i].segment_index,
            "text": all_segments[i].original_text[:140],
            "similarity": round(float(sims[i]), 4),
        })
        if len(results) >= top_n:
            break
    return results


@router.get("/analysis/{dataset_id}/segments/export.csv")
def export_segments_csv(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = _get_owned_dataset(dataset_id, db, user)
    segments = db.query(Segment).filter(Segment.dataset_id == dataset.id).order_by(Segment.segment_index).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["ID", "Segment", "Token Count", "Sentiment", "Confidence", "Topic", "Keywords"])
    for s in segments:
        writer.writerow([
            s.segment_index + 1,
            s.original_text,
            s.token_count,
            s.sentiment.label if s.sentiment else "",
            round(s.sentiment.confidence, 3) if s.sentiment else "",
            s.topics[0].topic_label if s.topics else "",
            "; ".join(k.keyword for k in s.keywords),
        ])
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="dataset_{dataset.id}_segments.csv"'},
    )


@router.get("/analysis/{dataset_id}/charts/{chart_name}")
def chart_data(dataset_id: int, chart_name: str, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = _get_owned_dataset(dataset_id, db, user)
    segments = db.query(Segment).filter(Segment.dataset_id == dataset.id).order_by(Segment.segment_index).all()

    builders = {
        "sentiment-distribution": visualization.sentiment_distribution,
        "sentiment-by-segment": visualization.sentiment_by_segment,
        "word-frequencies": visualization.word_frequencies,
        "topic-distribution": visualization.topic_distribution,
        "topic-trend": visualization.topic_trend,
        "keyword-relevance": visualization.keyword_relevance,
        "segment-length": visualization.segment_length_distribution,
    }
    builder = builders.get(chart_name)
    if not builder:
        raise HTTPException(status_code=404, detail="Unknown chart.")
    return JSONResponse(builder(segments))
