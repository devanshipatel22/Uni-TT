from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import (
    auth_router,
    faculty_router,
    import_export_router,
    master_router,
    reports_router,
    scheme_router,
    timetable_router,
)
from app.seed import seed_initial_data

app = FastAPI(title=settings.APP_NAME, version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _ensure_schema_columns():
    """Safely add new columns to existing tables when upgrading an existing SQLite/Postgres DB."""
    insp = inspect(engine)
    with engine.begin() as conn:
        if "programs" in insp.get_table_names():
            cols = {c["name"] for c in insp.get_columns("programs")}
            if "max_theory_block_size" not in cols:
                conn.execute(text("ALTER TABLE programs ADD COLUMN max_theory_block_size INTEGER DEFAULT 60"))
        if "student_batches" in insp.get_table_names():
            cols = {c["name"] for c in insp.get_columns("student_batches")}
            if "group_kind" not in cols:
                conn.execute(text("ALTER TABLE student_batches ADD COLUMN group_kind VARCHAR(30) DEFAULT 'practical_batch'"))
            if "assigned_faculty_id" not in cols:
                conn.execute(text("ALTER TABLE student_batches ADD COLUMN assigned_faculty_id INTEGER"))


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    _ensure_schema_columns()
    db = SessionLocal()
    try:
        seed_initial_data(db)
    finally:
        db.close()


app.include_router(auth_router.router)
app.include_router(master_router.router)
app.include_router(faculty_router.router)
app.include_router(scheme_router.router)
app.include_router(import_export_router.router)
app.include_router(timetable_router.router)
app.include_router(reports_router.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": settings.APP_NAME}
