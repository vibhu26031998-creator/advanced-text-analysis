import json
import traceback

from fastapi import APIRouter, Depends, Form, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.responses import RedirectResponse, JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db, SessionLocal
from app.deps import require_user
from app.models import User, Dataset, DatasetStatus, Segment, Sentiment, Keyword, Topic
from app.schemas import AnalysisConfig
from app.services import ingestion
from app.services.pipeline import run_pipeline, STAGES

router = APIRouter()

# In-memory progress tracker: {dataset_id: {"stage": str, "percent": int}}
# Fine for a single-process local app; would move to Redis for multi-worker deployments.
PROGRESS: dict[int, dict] = {}


def build_config(
    normalize_case: bool, remove_punctuation: bool, remove_special_chars: bool,
    remove_html: bool, remove_stopwords: bool, lemmatize: bool,
    segmentation_mode: str, custom_segment_size: int,
    use_tfidf: bool, use_embeddings: bool,
    analyze_sentiment: bool, analyze_keywords: bool, analyze_topics: bool, analyze_similarity: bool,
    topic_count: int,
) -> AnalysisConfig:
    return AnalysisConfig(
        normalize_case=normalize_case, remove_punctuation=remove_punctuation,
        remove_special_chars=remove_special_chars, remove_html=remove_html,
        remove_stopwords=remove_stopwords, lemmatize=lemmatize,
        segmentation_mode=segmentation_mode, custom_segment_size=custom_segment_size,
        use_tfidf=use_tfidf, use_embeddings=use_embeddings,
        analyze_sentiment=analyze_sentiment, analyze_keywords=analyze_keywords,
        analyze_topics=analyze_topics, analyze_similarity=analyze_similarity,
        topic_count=max(1, min(20, topic_count)),
    )


def _process_dataset(dataset_id: int, raw_text: str, config: AnalysisConfig):
    """Runs in a background thread (Starlette dispatches sync BackgroundTasks to a
    threadpool). Uses its own DB session — SQLAlchemy sessions are not thread-safe
    to share across requests/threads."""
    db = SessionLocal()
    try:
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not dataset:
            return
        dataset.status = DatasetStatus.processing
        db.commit()

        def progress_cb(stage, pct):
            PROGRESS[dataset_id] = {"stage": stage, "percent": pct}

        result = run_pipeline(raw_text, config, progress_cb=progress_cb)

        from app.services.features import top_terms_for_row

        for i, seg_text in enumerate(result["raw_segments"]):
            tokens = result["tokens_per_segment"][i]["tokens"]
            lemmas = result["tokens_per_segment"][i]["lemmas"]
            top_tfidf = top_terms_for_row(result["vectorizer"], result["tfidf_matrix"], i, top_n=10)

            segment = Segment(
                dataset_id=dataset.id,
                segment_index=i,
                original_text=seg_text,
                processed_text=result["processed_segments"][i],
                tokens_json=json.dumps(tokens),
                lemmas_json=json.dumps(lemmas),
                token_count=len(tokens),
                top_tfidf_terms_json=json.dumps(top_tfidf),
            )
            db.add(segment)
            db.flush()  # get segment.id before adding children

            sres = result["sentiment_results"][i]
            db.add(Sentiment(
                segment_id=segment.id, label=sres["label"],
                confidence=sres["confidence"], method=sres["method"],
            ))

            for kw in result["keyword_results"][i]:
                db.add(Keyword(
                    segment_id=segment.id, keyword=kw["keyword"],
                    relevance_score=kw["relevance_score"], frequency=kw["frequency"],
                ))

            topic_assignment = result["topic_assignments"][i]
            if topic_assignment:
                db.add(Topic(
                    segment_id=segment.id,
                    topic_index=topic_assignment["topic_index"],
                    topic_label=topic_assignment["topic_label"],
                    probability_score=topic_assignment["probability_score"],
                    top_terms_json=json.dumps(topic_assignment["top_terms"]),
                ))

        stats = result["stats"]
        dataset.total_words = stats["total_words"]
        dataset.total_segments = stats["total_segments"]
        dataset.total_tokens = stats["total_tokens"]
        dataset.unique_tokens = stats["unique_tokens"]
        dataset.positive_pct = stats["positive_pct"]
        dataset.negative_pct = stats["negative_pct"]
        dataset.neutral_pct = stats["neutral_pct"]
        dataset.avg_confidence = stats["avg_confidence"]
        dataset.overall_sentiment = stats["overall_sentiment"]
        dataset.processing_time_seconds = stats["processing_time_seconds"]
        dataset.sentiment_method = stats["sentiment_method"]
        dataset.embedding_method = result["embedding_method"]
        dataset.topic_method = result["topic_method"]
        dataset.status = DatasetStatus.completed

        db.commit()
        PROGRESS[dataset_id] = {"stage": "Completed", "percent": 100}

    except Exception as e:
        db.rollback()
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if dataset:
            dataset.status = DatasetStatus.failed
            dataset.error_message = f"{type(e).__name__}: {e}"
            db.commit()
        PROGRESS[dataset_id] = {"stage": "Failed", "percent": 100, "error": str(e)}
        traceback.print_exc()
    finally:
        db.close()


def _common_config_form(
    normalize_case: bool = Form(True), remove_punctuation: bool = Form(True),
    remove_special_chars: bool = Form(True), remove_html: bool = Form(True),
    remove_stopwords: bool = Form(True), lemmatize: bool = Form(True),
    segmentation_mode: str = Form("sentence"), custom_segment_size: int = Form(40),
    use_tfidf: bool = Form(True), use_embeddings: bool = Form(True),
    analyze_sentiment: bool = Form(True), analyze_keywords: bool = Form(True),
    analyze_topics: bool = Form(True), analyze_similarity: bool = Form(True),
    topic_count: int = Form(5),
) -> AnalysisConfig:
    return build_config(
        normalize_case, remove_punctuation, remove_special_chars, remove_html,
        remove_stopwords, lemmatize, segmentation_mode, custom_segment_size,
        use_tfidf, use_embeddings, analyze_sentiment, analyze_keywords,
        analyze_topics, analyze_similarity, topic_count,
    )


@router.post("/analysis/text")
async def analyze_text(
    background_tasks: BackgroundTasks,
    text: str = Form(...),
    dataset_name: str = Form("Pasted Text Analysis"),
    config: AnalysisConfig = Depends(_common_config_form),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    clean = (text or "").strip()
    if not clean:
        raise HTTPException(status_code=400, detail="Text input is empty.")

    dataset = Dataset(
        name=dataset_name.strip() or "Pasted Text Analysis",
        source_type="text",
        raw_text=clean,
        status=DatasetStatus.uploaded,
        uploaded_by_id=user.id,
        config_json=config.model_dump_json(),
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    background_tasks.add_task(_process_dataset, dataset.id, clean, config)
    return RedirectResponse(f"/processing/{dataset.id}", status_code=303)


@router.post("/analysis/upload")
async def analyze_upload(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    dataset_name: str = Form(""),
    config: AnalysisConfig = Depends(_common_config_form),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    raw_bytes = await file.read()
    max_bytes = 15 * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(status_code=400, detail="File exceeds the 15MB upload limit.")

    try:
        text = ingestion.extract_text_from_upload(file.filename, raw_bytes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    ext = file.filename.rsplit(".", 1)[-1].lower()

    dataset = Dataset(
        name=dataset_name.strip() or file.filename,
        source_type=ext,
        source_ref=file.filename,
        raw_text=text,
        status=DatasetStatus.uploaded,
        uploaded_by_id=user.id,
        config_json=config.model_dump_json(),
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    background_tasks.add_task(_process_dataset, dataset.id, text, config)
    return RedirectResponse(f"/processing/{dataset.id}", status_code=303)


@router.post("/analysis/url")
async def analyze_url(
    background_tasks: BackgroundTasks,
    url: str = Form(...),
    dataset_name: str = Form(""),
    config: AnalysisConfig = Depends(_common_config_form),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    try:
        text = ingestion.extract_text_from_url(url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    dataset = Dataset(
        name=dataset_name.strip() or url,
        source_type="url",
        source_ref=url,
        raw_text=text,
        status=DatasetStatus.uploaded,
        uploaded_by_id=user.id,
        config_json=config.model_dump_json(),
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    background_tasks.add_task(_process_dataset, dataset.id, text, config)
    return RedirectResponse(f"/processing/{dataset.id}", status_code=303)


@router.get("/analysis/{dataset_id}/status")
def analysis_status(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Not found")

    progress = PROGRESS.get(dataset_id, {"stage": STAGES[0], "percent": 0})
    return JSONResponse({
        "status": dataset.status.value if hasattr(dataset.status, "value") else str(dataset.status),
        "stage": progress.get("stage"),
        "percent": progress.get("percent", 0),
        "error": dataset.error_message,
    })
