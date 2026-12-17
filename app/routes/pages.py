from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.deps import require_user
from app.models import User, Dataset, DatasetStatus, Segment, Sentiment
from app.security import verify_password, hash_password

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db), user: User = Depends(require_user)):
    q = db.query(Dataset).filter(Dataset.uploaded_by_id == user.id)

    total_datasets = q.count()
    total_documents = total_datasets  # 1 dataset == 1 "document" in this model
    total_segments = db.query(func.coalesce(func.sum(Dataset.total_segments), 0)).filter(
        Dataset.uploaded_by_id == user.id
    ).scalar()
    analyses_completed = q.filter(Dataset.status == DatasetStatus.completed).count()

    completed_ids = [d.id for d in q.filter(Dataset.status == DatasetStatus.completed).all()]
    sentiment_counts = {"positive": 0, "negative": 0, "neutral": 0}
    avg_conf_sum, avg_conf_n = 0.0, 0
    if completed_ids:
        rows = (
            db.query(Sentiment.label, func.count(Sentiment.id))
            .join(Segment, Segment.id == Sentiment.segment_id)
            .filter(Segment.dataset_id.in_(completed_ids))
            .group_by(Sentiment.label)
            .all()
        )
        for label, cnt in rows:
            sentiment_counts[label] = cnt
        avg_row = (
            db.query(func.avg(Sentiment.confidence))
            .join(Segment, Segment.id == Sentiment.segment_id)
            .filter(Segment.dataset_id.in_(completed_ids))
            .scalar()
        )
        avg_conf_n = avg_row or 0.0

    recent = q.order_by(Dataset.upload_date.desc()).limit(8).all()

    return templates.TemplateResponse("dashboard.html", {
        "request": request, "user": user,
        "total_datasets": total_datasets,
        "total_documents": total_documents,
        "total_segments": total_segments,
        "analyses_completed": analyses_completed,
        "sentiment_counts": sentiment_counts,
        "avg_confidence": round(avg_conf_n or 0.0, 3),
        "recent": recent,
    })


@router.get("/new-analysis", response_class=HTMLResponse)
def new_analysis_page(request: Request, user: User = Depends(require_user)):
    return templates.TemplateResponse("new_analysis.html", {"request": request, "user": user})


@router.get("/processing/{dataset_id}", response_class=HTMLResponse)
def processing_page(dataset_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.uploaded_by_id == user.id).first()
    if not dataset:
        return RedirectResponse("/new-analysis", status_code=303)
    if dataset.status == DatasetStatus.completed:
        return RedirectResponse(f"/results/{dataset.id}", status_code=303)
    return templates.TemplateResponse("processing.html", {"request": request, "user": user, "dataset": dataset})


@router.get("/results/{dataset_id}", response_class=HTMLResponse)
def results_page(dataset_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.uploaded_by_id == user.id).first()
    if not dataset:
        return RedirectResponse("/datasets", status_code=303)
    if dataset.status != DatasetStatus.completed:
        return RedirectResponse(f"/processing/{dataset.id}", status_code=303)
    return templates.TemplateResponse("results.html", {"request": request, "user": user, "dataset": dataset})


@router.get("/datasets", response_class=HTMLResponse)
def datasets_page(request: Request, db: Session = Depends(get_db), user: User = Depends(require_user)):
    datasets = db.query(Dataset).filter(Dataset.uploaded_by_id == user.id).order_by(Dataset.upload_date.desc()).all()
    return templates.TemplateResponse("datasets.html", {"request": request, "user": user, "datasets": datasets})


@router.get("/history", response_class=HTMLResponse)
def history_page(request: Request, db: Session = Depends(get_db), user: User = Depends(require_user)):
    datasets = db.query(Dataset).filter(Dataset.uploaded_by_id == user.id).order_by(Dataset.upload_date.desc()).all()
    return templates.TemplateResponse("history.html", {"request": request, "user": user, "datasets": datasets})


@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, user: User = Depends(require_user)):
    return templates.TemplateResponse("settings.html", {"request": request, "user": user, "message": None, "error": None})


@router.post("/settings/profile")
def update_profile(request: Request, name: str = Form(...), db: Session = Depends(get_db), user: User = Depends(require_user)):
    user.name = name.strip() or user.name
    db.commit()
    return templates.TemplateResponse("settings.html", {"request": request, "user": user, "message": "Profile updated.", "error": None})


@router.post("/settings/password")
def update_password(
    request: Request,
    current_password: str = Form(...),
    new_password: str = Form(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_user),
):
    if not verify_password(current_password, user.hashed_password):
        return templates.TemplateResponse("settings.html", {"request": request, "user": user, "message": None, "error": "Current password is incorrect."})
    if len(new_password) < 8:
        return templates.TemplateResponse("settings.html", {"request": request, "user": user, "message": None, "error": "New password must be at least 8 characters."})
    user.hashed_password = hash_password(new_password)
    db.commit()
    return templates.TemplateResponse("settings.html", {"request": request, "user": user, "message": "Password changed.", "error": None})


@router.get("/help", response_class=HTMLResponse)
def help_page(request: Request, user: User = Depends(require_user)):
    return templates.TemplateResponse("help.html", {"request": request, "user": user})
