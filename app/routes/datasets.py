from fastapi import APIRouter, Depends, Form, HTTPException
from fastapi.responses import RedirectResponse, PlainTextResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_user
from app.models import User, Dataset

router = APIRouter()


def _get_owned_dataset(dataset_id: int, db: Session, user: User) -> Dataset:
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.uploaded_by_id == user.id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    return dataset


@router.post("/datasets/{dataset_id}/rename")
def rename_dataset(dataset_id: int, name: str = Form(...), db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = _get_owned_dataset(dataset_id, db, user)
    dataset.name = name.strip() or dataset.name
    db.commit()
    return RedirectResponse("/datasets", status_code=303)


@router.post("/datasets/{dataset_id}/delete")
def delete_dataset(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = _get_owned_dataset(dataset_id, db, user)
    db.delete(dataset)
    db.commit()
    return RedirectResponse("/datasets", status_code=303)


@router.get("/datasets/{dataset_id}/download")
def download_dataset(dataset_id: int, db: Session = Depends(get_db), user: User = Depends(require_user)):
    dataset = _get_owned_dataset(dataset_id, db, user)
    return PlainTextResponse(
        dataset.raw_text,
        headers={"Content-Disposition": f'attachment; filename="dataset_{dataset.id}.txt"'},
    )
