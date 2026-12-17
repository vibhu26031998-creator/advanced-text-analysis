from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from fastapi.exceptions import HTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.database import init_db, SessionLocal
from app.models import User, UserRole
from app.security import hash_password
from app.routes import auth, pages, analyze, api, datasets, reports, admin

app = FastAPI(title="Advanced Text Segment Analysis")

app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(auth.router)
app.include_router(pages.router)
app.include_router(analyze.router)
app.include_router(api.router)
app.include_router(datasets.router)
app.include_router(reports.router)
app.include_router(admin.router)


@app.exception_handler(StarletteHTTPException)
async def redirect_aware_exception_handler(request: Request, exc: StarletteHTTPException):
    """
    require_user() raises HTTPException(303, headers={"Location": "/login"})
    when there's no valid session. Turn that into a real redirect instead of
    a JSON body, and otherwise fall back to a plain error page for API-style
    JSON callers vs a simple message for everyone else.
    """
    if exc.status_code == 303 and exc.headers and "Location" in exc.headers:
        return RedirectResponse(exc.headers["Location"], status_code=303)

    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.on_event("startup")
def on_startup():
    init_db()
    _seed_demo_data()


def _seed_demo_data():
    """Creates a default admin account on first run so the app is usable
    immediately (Demo Login). Clearly a development convenience — change
    or remove this in a real deployment."""
    db = SessionLocal()
    try:
        if db.query(User).count() == 0:
            demo_admin = User(
                name="Demo Administrator",
                email="admin@demo.local",
                hashed_password=hash_password("ChangeMe123!"),
                role=UserRole.admin,
            )
            demo_analyst = User(
                name="Demo Analyst",
                email="analyst@demo.local",
                hashed_password=hash_password("ChangeMe123!"),
                role=UserRole.analyst,
            )
            db.add_all([demo_admin, demo_analyst])
            db.commit()
    finally:
        db.close()
