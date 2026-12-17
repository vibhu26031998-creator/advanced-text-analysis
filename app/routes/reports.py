import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_user
from app.models import User, Dataset, Segment, DatasetStatus, Report
from app.services.reports import generate_pdf_report, generate_docx_report

router = APIRouter(prefix="/reports")


def _get_owned_completed_dataset(dataset_id: int, db: Session, user: User) -> Dataset:
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.uploaded_by_id == user.id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if dataset.status != DatasetStatus.completed:
        raise HTTPException(status_code=400, detail="Analysis is not complete yet.")
    return dataset


@router.post("/{dataset_id}/generate")
def generate_report(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = _get_owned_completed_dataset(dataset_id, db, user)
    segments = db.query(Segment).filter(Segment.dataset_id == dataset.id).order_by(Segment.segment_index).all()
    if not segments:
        raise HTTPException(status_code=400, detail="No segments to report on.")

    pdf_path = generate_pdf_report(dataset, segments)
    docx_path = generate_docx_report(dataset, segments)

    report = Report(dataset_id=dataset.id, generated_by_id=user.id, pdf_path=pdf_path, docx_path=docx_path)
    db.add(report)
    db.commit()

    return RedirectResponse(f"/results/{dataset.id}?tab=reports", status_code=303)


@router.get("/{dataset_id}/pdf")
def download_pdf(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = _get_owned_completed_dataset(dataset_id, db, user)
    segments = db.query(Segment).filter(Segment.dataset_id == dataset.id).order_by(Segment.segment_index).all()
    path = generate_pdf_report(dataset, segments)  # regenerate fresh from current DB state
    if not os.path.exists(path):
        raise HTTPException(status_code=500, detail="Report file could not be created.")
    return FileResponse(path, media_type="application/pdf", filename=f"{dataset.name}_report.pdf")


@router.get("/{dataset_id}/docx")
def download_docx(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = _get_owned_completed_dataset(dataset_id, db, user)
    segments = db.query(Segment).filter(Segment.dataset_id == dataset.id).order_by(Segment.segment_index).all()
    path = generate_docx_report(dataset, segments)
    if not os.path.exists(path):
        raise HTTPException(status_code=500, detail="Report file could not be created.")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"{dataset.name}_report.docx",
    )
