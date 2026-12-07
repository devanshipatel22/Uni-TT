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
    tables = set(insp.get_table_names())
    with engine.begin() as conn:
        if "departments" in tables:
            cols = {c["name"] for c in insp.get_columns("departments")}
            if "head_name" not in cols:
                conn.execute(text("ALTER TABLE departments ADD COLUMN head_name VARCHAR(150)"))
        if "faculty_shifts" in tables:
            cols = {c["name"] for c in insp.get_columns("faculty_shifts")}
            if "working_days" not in cols:
                conn.execute(text("ALTER TABLE faculty_shifts ADD COLUMN working_days TEXT"))
        if "programs" in tables:
            cols = {c["name"] for c in insp.get_columns("programs")}
            if "max_theory_block_size" not in cols:
                conn.execute(text("ALTER TABLE programs ADD COLUMN max_theory_block_size INTEGER DEFAULT 60"))
        if "student_batches" in tables:
            cols = {c["name"] for c in insp.get_columns("student_batches")}
            if "group_kind" not in cols:
                conn.execute(text("ALTER TABLE student_batches ADD COLUMN group_kind VARCHAR(30) DEFAULT 'practical_batch'"))
            if "assigned_faculty_id" not in cols:
                conn.execute(text("ALTER TABLE student_batches ADD COLUMN assigned_faculty_id INTEGER"))
        if "teaching_scheme_entries" in tables:
            cols = {c["name"] for c in insp.get_columns("teaching_scheme_entries")}
            add_cols = [
                ("sr_no", "VARCHAR(20)"),
                ("short_name", "VARCHAR(60)"),
                ("category", "VARCHAR(120)"),
                ("weekly_tutorials", "INTEGER DEFAULT 0"),
                ("contact_hours", "FLOAT DEFAULT 0"),
                ("credits", "FLOAT DEFAULT 0"),
                ("cie_theory", "FLOAT DEFAULT 0"),
                ("cie_practical", "FLOAT DEFAULT 0"),
                ("ese_theory", "FLOAT DEFAULT 0"),
                ("ese_practical", "FLOAT DEFAULT 0"),
                ("total_marks", "FLOAT DEFAULT 0"),
                ("is_elective_group", "BOOLEAN DEFAULT FALSE"),
                ("upload_id", "INTEGER"),
                ("formula_warnings", "TEXT"),
                ("created_by", "VARCHAR(80)"),
                ("updated_by", "VARCHAR(80)"),
                ("updated_at", "TIMESTAMP"),
            ]
            for cname, ctype in add_cols:
                if cname not in cols:
                    conn.execute(text(f"ALTER TABLE teaching_scheme_entries ADD COLUMN {cname} {ctype}"))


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
