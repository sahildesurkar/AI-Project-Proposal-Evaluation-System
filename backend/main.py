"""
main.py
────────
FastAPI application entry point.

WHAT HAPPENS ON STARTUP:
  1. All 10 database tables are ensured.
  2. The Sentence Transformer model is loaded into memory.
  3. (Optional) FAISS index is built from existing embeddings.
  4. All routers are registered: auth, submissions, faculty, hod, similarity.
  5. CORS is configured so the React frontend can call this API.

RUN THE SERVER:
  cd backend
  uvicorn main:app --reload --port 8000
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import settings
from database import Base, SessionLocal, engine
from models import Department, Faculty, HOD, Section
from core.security import hash_password
from routers import auth, faculty, hod, similarity, submissions
from services.nlp_service import load_model
from services.similarity_service import build_faiss_index


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs ONCE when the server starts (loads ML models and preps DB).
    """
    print("=" * 55)
    print("  AI-Powered Similarity Detection System — Starting Up")
    print("=" * 55)

    # 1. Create all 10 database tables if they do not exist
    print("[DB] Ensuring clean schema tables...")
    Base.metadata.create_all(bind=engine)
    print("[DB] Schema verified.")

    # 2. Seed initial department & HOD / Faculty if database is fresh
    _seed_initial_accounts()

    # 3. Load the Sentence Transformer model
    load_model()

    # 4. Build FAISS index from existing embeddings
    db = SessionLocal()
    try:
        build_faiss_index(db)
    finally:
        db.close()

    print("[Server] Ready to accept requests.")
    print("  API Docs: http://127.0.0.1:8000/docs")
    print("=" * 55)

    yield

    print("[Server] Shutting down.")


def _seed_initial_accounts():
    """Ensure CSE Department, HOD, and Faculty exist."""
    db = SessionLocal()
    try:
        cse = db.query(Department).filter(Department.department_code == "CSE").first()
        if not cse:
            cse = Department(
                department_name="Computer Science & Engineering",
                department_code="CSE",
                description="Department of Computer Science & Engineering",
                is_active=True,
            )
            db.add(cse)
            db.commit()
            db.refresh(cse)

            for s_name in ["CSE-A", "CSE-B", "CSE-C"]:
                db.add(Section(
                    department_id=cse.id,
                    section_name=s_name,
                    academic_year="2026-2027",
                    semester="5",
                    is_active=True,
                ))
            db.commit()

        # Seed HOD if not present
        hod_exists = db.query(HOD).filter(HOD.email == "hod_cse@college.edu").first()
        if not hod_exists:
            db.add(HOD(
                hod_code="HOD_CSE_01",
                name="Dr. K. S. Ramanujan",
                email="hod_cse@college.edu",
                password_hash=hash_password("HodPass@123"),
                dept_id=cse.id,
                is_active=True,
            ))
            db.commit()

        # Seed Faculty if not present
        fac_exists = db.query(Faculty).filter(Faculty.email == "prof_cse@college.edu").first()
        if not fac_exists:
            db.add(Faculty(
                faculty_code="FAC_CSE_01",
                name="Prof. Rajesh Sharma",
                email="prof_cse@college.edu",
                password_hash=hash_password("FacultyPass@123"),
                dept_id=cse.id,
                permission_level="department",
                assigned_sections="CSE-A,CSE-B,CSE-C",
                is_active=True,
            ))
            db.commit()
    except Exception as e:
        print(f"[DB] Initial seed check note: {e}")
    finally:
        db.close()


# ── Create FastAPI application ────────────────────────────────────
app = FastAPI(
    title="AI Similarity Detection System",
    description=(
        "AI-Powered Project Proposal Evaluation and Similarity Detection System. "
        "Features independent Student, Faculty, and HOD portals."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register all routers ──────────────────────────────────────────
app.include_router(auth.router)
app.include_router(submissions.router)
app.include_router(similarity.router)
app.include_router(faculty.router)
app.include_router(hod.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "status": "running",
        "message": "AI Similarity Detection System API v2.0",
        "portals": {
            "student": "/auth/student/login",
            "faculty": "/auth/faculty/login",
            "hod": "/auth/hod/login",
        },
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "version": "2.0.0"}
