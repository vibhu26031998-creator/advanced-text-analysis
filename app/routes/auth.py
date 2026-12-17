from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, UserRole
from app.security import hash_password, verify_password, create_access_token, COOKIE_NAME
from app.security import blacklist_token
from app.deps import get_current_user

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    if get_current_user(request, db):
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@router.post("/login")
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    remember_me: bool = Form(False),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == email.lower().strip()).first()
    if not user or not verify_password(password, user.hashed_password):
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "Invalid email or password."},
            status_code=401,
        )
    if not user.is_active:
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "error": "This account has been deactivated."},
            status_code=403,
        )

    expire_minutes = 60 * 24 * 14 if remember_me else None
    token = create_access_token({"sub": str(user.id), "role": user.role.value}, expire_minutes)

    response = RedirectResponse("/", status_code=303)
    response.set_cookie(
        COOKIE_NAME, token, httponly=True, samesite="lax",
        max_age=60 * 60 * 24 * 14 if remember_me else None,
    )
    return response


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, db: Session = Depends(get_db)):
    if get_current_user(request, db):
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse("register.html", {"request": request, "error": None})


@router.post("/register")
def register_submit(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    role: str = Form("analyst"),
    db: Session = Depends(get_db),
):
    email_norm = email.lower().strip()
    if db.query(User).filter(User.email == email_norm).first():
        return templates.TemplateResponse(
            "register.html",
            {"request": request, "error": "An account with that email already exists."},
            status_code=400,
        )
    if len(password) < 8:
        return templates.TemplateResponse(
            "register.html",
            {"request": request, "error": "Password must be at least 8 characters."},
            status_code=400,
        )

    try:
        role_enum = UserRole(role)
    except ValueError:
        role_enum = UserRole.analyst
    # Only allow self-registration as analyst or business_user; admin accounts
    # must be promoted by an existing admin via the Admin Panel.
    if role_enum == UserRole.admin:
        role_enum = UserRole.analyst

    user = User(name=name.strip(), email=email_norm, hashed_password=hash_password(password), role=role_enum)
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": str(user.id), "role": user.role.value})
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(COOKIE_NAME, token, httponly=True, samesite="lax")
    return response


@router.get("/logout")
def logout(request: Request):
    token = request.cookies.get(COOKIE_NAME)
    if token:
        blacklist_token(token)
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(COOKIE_NAME)
    return response
