from fastapi import APIRouter, Depends, Form, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.deps import require_admin
from app.models import User, UserRole, Dataset, DatasetStatus
from app.security import hash_password

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory="app/templates")


@router.get("", response_class=HTMLResponse)
def admin_dashboard(request: Request, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    total_users = db.query(func.count(User.id)).scalar()
    active_users = db.query(func.count(User.id)).filter(User.is_active.is_(True)).scalar()
    total_datasets = db.query(func.count(Dataset.id)).scalar()
    total_analyses = db.query(func.count(Dataset.id)).filter(Dataset.status == DatasetStatus.completed).scalar()
    avg_processing = db.query(func.avg(Dataset.processing_time_seconds)).filter(
        Dataset.status == DatasetStatus.completed
    ).scalar()

    users = db.query(User).order_by(User.created_at.desc()).all()

    return templates.TemplateResponse("admin.html", {
        "request": request, "user": admin,
        "total_users": total_users, "active_users": active_users,
        "total_datasets": total_datasets, "total_analyses": total_analyses,
        "avg_processing": round(avg_processing or 0.0, 2),
        "users": users, "roles": [r.value for r in UserRole],
        "message": None,
    })


@router.post("/users/add")
def add_user(
    name: str = Form(...), email: str = Form(...), password: str = Form(...), role: str = Form("analyst"),
    db: Session = Depends(get_db), admin: User = Depends(require_admin),
):
    email_norm = email.lower().strip()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=400, detail="Email already registered.")
    try:
        role_enum = UserRole(role)
    except ValueError:
        role_enum = UserRole.analyst
    user = User(name=name.strip(), email=email_norm, hashed_password=hash_password(password), role=role_enum)
    db.add(user)
    db.commit()
    return RedirectResponse("/admin", status_code=303)


@router.post("/users/{user_id}/role")
def change_role(user_id: int, role: str = Form(...), db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    try:
        target.role = UserRole(role)
        db.commit()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid role.")
    return RedirectResponse("/admin", status_code=303)


@router.post("/users/{user_id}/toggle-active")
def toggle_active(user_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account.")
    target.is_active = not target.is_active
    db.commit()
    return RedirectResponse("/admin", status_code=303)


@router.post("/users/{user_id}/delete")
def delete_user(user_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot delete your own account.")
    db.delete(target)
    db.commit()
    return RedirectResponse("/admin", status_code=303)
