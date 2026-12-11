"""
models.py
──────────
Clean, purposeful SQLAlchemy ORM models (10 required tables):
  1. departments             → Academic departments (e.g. CSE, ECE)
  2. sections                → Department sections (e.g. CSE-A, CSE-B, CSE-C)
  3. students                → Student credentials & profile (project_id NULL until approved)
  4. faculty                 → Faculty credentials, department & section permissions
  5. hods                    → Head of Department credentials & governance
  6. under_review_projects   → Submitted proposals pending review or AI-rejected
  7. projects                → Exclusively approved projects (corpus for AI comparison)
  8. embeddings              → Pre-computed 384-d Sentence-BERT vector representations
  9. similarity_reports      → Detailed multi-section similarity reports & verdicts
  10. faculty_reviews        → Review decisions, comments, and audit timestamps

Removed unnecessary / duplicate tables:
  - email_verifications: Replaced by in-memory short-lived OTP cache with rate limiting
  - users: Redundant duplicate table; replaced by independent students, faculty, and hods tables
  - faculty_profiles: Merged directly into the faculty table
  - faculty_sections: Merged into faculty.assigned_sections directly
"""

from datetime import datetime
from sqlalchemy import (
    Boolean, Column, DateTime, Enum, Float, ForeignKey,
    Integer, String, Text, UniqueConstraint
)
from sqlalchemy.orm import relationship

from database import Base


# ─────────────────────────────────────────────
# 1. DEPARTMENTS
# ─────────────────────────────────────────────
class Department(Base):
    __tablename__ = "departments"

    id              = Column(Integer, primary_key=True, index=True)
    department_name = Column(String(150), unique=True, nullable=False)
    department_code = Column(String(30), unique=True, nullable=False)   # e.g. "CSE"
    description     = Column(Text, nullable=True)
    is_active       = Column(Boolean, default=True, nullable=False)
    created_at      = Column(DateTime, default=datetime.utcnow)

    # Relationships
    sections              = relationship("Section", back_populates="department", cascade="all, delete-orphan")
    students              = relationship("Student", back_populates="department")
    faculty_members       = relationship("Faculty", back_populates="department")
    hods                  = relationship("HOD", back_populates="department")
    under_review_projects = relationship("UnderReviewProject", back_populates="department")
    approved_projects     = relationship("Project", back_populates="department")


# ─────────────────────────────────────────────
# 2. SECTIONS
# ─────────────────────────────────────────────
class Section(Base):
    __tablename__ = "sections"

    id            = Column(Integer, primary_key=True, index=True)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="CASCADE"), nullable=False)
    section_name  = Column(String(50), nullable=False)   # e.g. "CSE-A", "CSE-B", "CSE-C"
    academic_year = Column(String(20), default="2026-2027", nullable=False)
    semester      = Column(String(10), default="5", nullable=False)
    is_active     = Column(Boolean, default=True, nullable=False)
    created_at    = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("department_id", "section_name", "academic_year", "semester", name="uq_dept_sec_year_sem"),
    )

    department = relationship("Department", back_populates="sections")


# ─────────────────────────────────────────────
# 3. STUDENTS TABLE
# ─────────────────────────────────────────────
class Student(Base):
    __tablename__ = "students"

    student_id    = Column(Integer, primary_key=True, index=True)
    usn           = Column(String(30), unique=True, nullable=False, index=True)
    name          = Column(String(120), nullable=False)
    section       = Column(String(50), nullable=False)               # e.g. "CSE-A"
    email         = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    dept_id       = Column(Integer, ForeignKey("departments.id"), nullable=False)
    
    # IMPORTANT: project_id stores ONLY the ID of the student's approved project.
    # Before approval, project_id MUST remain NULL.
    project_id    = Column(
        Integer,
        ForeignKey("projects.project_id", use_alter=True, name="fk_students_project_id", ondelete="SET NULL"),
        nullable=True,
    )
    academic_year = Column(String(20), default="2026-2027", nullable=False)
    semester      = Column(String(10), default="5", nullable=False)
    created_at    = Column(DateTime, default=datetime.utcnow)

    # Relationships
    department            = relationship("Department", back_populates="students")
    approved_project      = relationship("Project", foreign_keys=[project_id], post_update=True)
    under_review_projects = relationship(
        "UnderReviewProject",
        back_populates="student",
        foreign_keys="UnderReviewProject.student_usn",
        cascade="all, delete-orphan",
    )


# ─────────────────────────────────────────────
# 4. FACULTY TABLE
# ─────────────────────────────────────────────
class Faculty(Base):
    __tablename__ = "faculty"

    faculty_id        = Column(Integer, primary_key=True, index=True)
    faculty_code      = Column(String(50), unique=True, nullable=False, index=True) # e.g. "FAC_CSE_01"
    name              = Column(String(120), nullable=False)
    email             = Column(String(120), unique=True, nullable=False, index=True)
    password_hash     = Column(String(255), nullable=False)
    dept_id           = Column(Integer, ForeignKey("departments.id"), nullable=False)
    permission_level  = Column(Enum("department", "section"), default="department", nullable=False)
    assigned_sections = Column(String(255), default="", nullable=True) # e.g. "CSE-A,CSE-B"
    is_active         = Column(Boolean, default=True, nullable=False)
    created_at        = Column(DateTime, default=datetime.utcnow)

    department = relationship("Department", back_populates="faculty_members")
    reviews    = relationship("FacultyReview", back_populates="faculty")


# ─────────────────────────────────────────────
# 5. HOD TABLE (Head of Department)
# ─────────────────────────────────────────────
class HOD(Base):
    __tablename__ = "hods"

    hod_id        = Column(Integer, primary_key=True, index=True)
    hod_code      = Column(String(50), unique=True, nullable=False, index=True) # e.g. "HOD_CSE_01"
    name          = Column(String(120), nullable=False)
    email         = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    dept_id       = Column(Integer, ForeignKey("departments.id"), nullable=False)
    is_active     = Column(Boolean, default=True, nullable=False)
    created_at    = Column(DateTime, default=datetime.utcnow)

    department = relationship("Department", back_populates="hods")


# ─────────────────────────────────────────────
# 6. PROJECTS TABLE (Approved Projects ONLY)
# ─────────────────────────────────────────────
class Project(Base):
    __tablename__ = "projects"

    project_id      = Column(Integer, primary_key=True, index=True)
    student_usn     = Column(String(30), ForeignKey("students.usn"), nullable=False, index=True)
    project_title   = Column(String(255), nullable=False)
    project_details = Column(Text, nullable=False)   # Structured JSON with 9 key points
    dept_id         = Column(Integer, ForeignKey("departments.id"), nullable=False)
    approval_date   = Column(DateTime, default=datetime.utcnow)

    # Metadata
    academic_year     = Column(String(20), default="2026-2027", nullable=True)
    semester          = Column(String(10), default="5", nullable=True)
    section           = Column(String(50), nullable=True)
    synopsis_pdf_path = Column(String(255), nullable=True)

    # Relationships
    department = relationship("Department", back_populates="approved_projects")
    student    = relationship("Student", foreign_keys=[student_usn], back_populates=None)
    embedding  = relationship("Embedding", back_populates="project", uselist=False, cascade="all, delete-orphan")
    report     = relationship("SimilarityReport", back_populates="project", uselist=False, cascade="all, delete-orphan")
    reviews    = relationship("FacultyReview", back_populates="project", cascade="all, delete-orphan")


# ─────────────────────────────────────────────
# 7. UNDER REVIEW PROJECTS TABLE (Proposals not yet approved)
# ─────────────────────────────────────────────
class UnderReviewProject(Base):
    __tablename__ = "under_review_projects"

    review_project_id = Column(Integer, primary_key=True, index=True)
    student_usn       = Column(String(30), ForeignKey("students.usn", ondelete="CASCADE"), nullable=False, index=True)
    project_title     = Column(String(255), nullable=False)
    project_details   = Column(Text, nullable=False)   # Structured JSON with 9 key points
    submission_date   = Column(DateTime, default=datetime.utcnow, index=True)
    similarity_score  = Column(Float, nullable=True)
    
    # Statuses: waiting_review | under_review | rejected_by_ai | rejected_by_faculty | revision | withdrawn
    status            = Column(String(40), default="waiting_review", nullable=False, index=True)

    # Department & Section context for isolation
    dept_id           = Column(Integer, ForeignKey("departments.id"), nullable=False)
    section           = Column(String(50), nullable=True)
    academic_year     = Column(String(20), default="2026-2027", nullable=True)
    semester          = Column(String(10), default="5", nullable=True)
    synopsis_pdf_path = Column(String(255), nullable=True)

    # Concurrent Review Lock
    review_locked_by  = Column(Integer, ForeignKey("faculty.faculty_id", ondelete="SET NULL"), nullable=True)
    review_locked_at  = Column(DateTime, nullable=True)

    # Rejection Metadata
    rejection_reason           = Column(Text, nullable=True)
    rejection_type             = Column(String(50), nullable=True)
    rejection_timestamp        = Column(DateTime, nullable=True)
    most_similar_project_id    = Column(Integer, nullable=True)
    most_similar_project_title = Column(String(255), nullable=True)
    withdrawal_reason          = Column(Text, nullable=True)

    # Relationships
    student        = relationship("Student", back_populates="under_review_projects", foreign_keys=[student_usn])
    department     = relationship("Department", back_populates="under_review_projects")
    locked_faculty = relationship("Faculty", foreign_keys=[review_locked_by])

    embedding   = relationship("Embedding", back_populates="under_review_project", uselist=False, cascade="all, delete-orphan")
    report      = relationship("SimilarityReport", back_populates="under_review_project", uselist=False, cascade="all, delete-orphan")
    reviews     = relationship("FacultyReview", back_populates="under_review_project", cascade="all, delete-orphan")


# ─────────────────────────────────────────────
# 8. EMBEDDINGS (Sentence-BERT Vectors)
# ─────────────────────────────────────────────
class Embedding(Base):
    __tablename__ = "embeddings"

    id                = Column(Integer, primary_key=True, index=True)
    project_id        = Column(Integer, ForeignKey("projects.project_id", ondelete="CASCADE"), unique=True, nullable=True)
    review_project_id = Column(Integer, ForeignKey("under_review_projects.review_project_id", ondelete="CASCADE"), unique=True, nullable=True)
    vector_json       = Column(Text, nullable=False)   # 384 serialized float numbers
    model_used        = Column(String(100), default="all-MiniLM-L6-v2")
    created_at        = Column(DateTime, default=datetime.utcnow)

    project              = relationship("Project", back_populates="embedding")
    under_review_project = relationship("UnderReviewProject", back_populates="embedding")


# ─────────────────────────────────────────────
# 9. SIMILARITY REPORTS
# ─────────────────────────────────────────────
class SimilarityReport(Base):
    __tablename__ = "similarity_reports"

    id                     = Column(Integer, primary_key=True, index=True)
    project_id             = Column(Integer, ForeignKey("projects.project_id", ondelete="CASCADE"), unique=True, nullable=True)
    review_project_id      = Column(Integer, ForeignKey("under_review_projects.review_project_id", ondelete="CASCADE"), unique=True, nullable=True)
    top_score              = Column(Float, nullable=True)
    top_matches_json       = Column(Text, nullable=True)
    section_breakdown_json = Column(Text, nullable=True)
    llm_explanation        = Column(Text, nullable=True)
    suggestions            = Column(Text, nullable=True)
    verdict                = Column(String(50), nullable=True)
    generated_at           = Column(DateTime, default=datetime.utcnow)

    project              = relationship("Project", back_populates="report")
    under_review_project = relationship("UnderReviewProject", back_populates="report")


# ─────────────────────────────────────────────
# 10. FACULTY REVIEWS
# ─────────────────────────────────────────────
class FacultyReview(Base):
    __tablename__ = "faculty_reviews"

    id                = Column(Integer, primary_key=True, index=True)
    project_id        = Column(Integer, ForeignKey("projects.project_id", ondelete="CASCADE"), nullable=True)
    review_project_id = Column(Integer, ForeignKey("under_review_projects.review_project_id", ondelete="CASCADE"), nullable=True)
    faculty_id        = Column(Integer, ForeignKey("faculty.faculty_id"), nullable=False)
    decision          = Column(String(40), nullable=False)  # "approved", "rejected", "revision_requested"
    comments          = Column(Text, nullable=True)
    reviewed_at       = Column(DateTime, default=datetime.utcnow)

    project              = relationship("Project", back_populates="reviews")
    under_review_project = relationship("UnderReviewProject", back_populates="reviews")
    faculty              = relationship("Faculty", back_populates="reviews")
