"""
schemas.py
───────────
Pydantic schemas for request validation and response serialization.
Supports independent Student, Faculty, and HOD portals, in-memory Email OTP,
Structured Synopsis Extraction (9 key points), Weighted AI Similarity,
and FIFO Review Queues.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# ─────────────────────────────────────────────
# 1. DEPARTMENTS & SECTIONS
# ─────────────────────────────────────────────

class DepartmentCreate(BaseModel):
    department_name: str
    department_code: str
    description: Optional[str] = None
    is_active: bool = True


class DepartmentUpdate(BaseModel):
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class SectionCreate(BaseModel):
    department_id: int
    section_name: str
    academic_year: str = "2026-2027"
    semester: str = "5"
    is_active: bool = True


class SectionUpdate(BaseModel):
    section_name: Optional[str] = None
    academic_year: Optional[str] = None
    semester: Optional[str] = None
    is_active: Optional[bool] = None


class SectionOut(BaseModel):
    id: int
    department_id: int
    section_name: str
    academic_year: str
    semester: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class DepartmentOut(BaseModel):
    id: int
    department_name: str
    department_code: str
    description: Optional[str] = None
    is_active: bool
    created_at: datetime
    sections: List[SectionOut] = []

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────
# 2. AUTH & SEPARATE CREDENTIALS
# ─────────────────────────────────────────────

class OTPRequest(BaseModel):
    email: EmailStr
    purpose: str = "register"


class OTPVerify(BaseModel):
    email: EmailStr
    otp: str
    purpose: str = "register"


class StudentRegister(BaseModel):
    name: str
    email: EmailStr
    password: str
    student_usn: str
    department_id: int
    section_id: int
    academic_year: str = "2026-2027"
    semester: str = "5"
    otp: Optional[str] = None


class StudentLogin(BaseModel):
    email: EmailStr
    password: str


class FacultyLogin(BaseModel):
    email: EmailStr
    password: str


class HODLogin(BaseModel):
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    """Universal/Legacy login payload."""
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str                       # "student" | "faculty" | "hod"
    name: str
    user_id: int
    usn: Optional[str] = None
    faculty_code: Optional[str] = None
    hod_code: Optional[str] = None
    department_id: Optional[int] = None
    department_code: Optional[str] = None
    department_name: Optional[str] = None
    section_name: Optional[str] = None
    permission_level: Optional[str] = None


class UserOut(BaseModel):
    id: int
    usn: Optional[str] = None
    faculty_code: Optional[str] = None
    hod_code: Optional[str] = None
    name: str
    email: str
    role: str
    is_active: bool = True
    created_at: datetime
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    section_name: Optional[str] = None
    permission_level: Optional[str] = None

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────
# 3. PDF SYNOPSIS EXTRACTION & 9 KEY POINTS
# ─────────────────────────────────────────────

class ExtractedSynopsis(BaseModel):
    """Structured project information extracted from uploaded synopsis PDF."""
    title: str = ""
    problem_stmt: str = ""
    proposed_soln: str = ""
    objectives: str = ""
    key_features: str = ""
    methodology: str = ""
    technologies: str = ""
    expected_outcomes: str = ""
    keywords: str = ""
    raw_text: Optional[str] = None
    file_path: Optional[str] = None
    total_words: int = 0


class SubmissionCreate(BaseModel):
    """
    Final student submission payload with all 9 confirmed structured key points.
    """
    title: str
    problem_stmt: str
    proposed_soln: Optional[str] = "Not specified in synopsis"
    objectives: Optional[str] = "Not specified in synopsis"
    key_features: Optional[str] = "Not specified in synopsis"
    methodology: Optional[str] = "Not specified in synopsis"
    technologies: Optional[str] = "Not specified in synopsis"
    expected_outcomes: Optional[str] = "Not specified in synopsis"
    keywords: Optional[str] = "General Computer Science"
    synopsis_pdf_path: Optional[str] = None


class SubmissionOut(BaseModel):
    id: int
    user_id: int
    student_name: Optional[str] = None
    student_usn: Optional[str] = None
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    section_id: Optional[int] = None
    section_name: Optional[str] = None
    academic_year: Optional[str] = None
    semester: Optional[str] = None

    # The 9 Structured Key Points
    title: str
    problem_stmt: str
    proposed_soln: Optional[str] = None
    objectives: Optional[str] = None
    key_features: Optional[str] = None
    methodology: Optional[str] = None
    technologies: Optional[str] = None
    expected_outcomes: Optional[str] = None
    keywords: Optional[str] = None
    synopsis_pdf_path: Optional[str] = None

    status: str
    queue_position: Optional[int] = None
    review_locked_by: Optional[int] = None
    review_locked_by_name: Optional[str] = None
    withdrawal_reason: Optional[str] = None
    rejection_reason: Optional[str] = None
    rejection_type: Optional[str] = None
    rejection_timestamp: Optional[datetime] = None
    most_similar_project_id: Optional[int] = None
    most_similar_project_title: Optional[str] = None
    submitted_at: datetime
    top_score_percent: Optional[str] = None

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────
# 4. SIMILARITY CHECK & COMPARISON
# ─────────────────────────────────────────────

class SectionScoreBreakdown(BaseModel):
    problem_stmt_score: Optional[float] = None
    proposed_soln_score: Optional[float] = None
    objectives_score: Optional[float] = None
    key_features_score: Optional[float] = None
    methodology_score: Optional[float] = None
    expected_outcomes_score: Optional[float] = None
    title_score: Optional[float] = None
    technologies_score: Optional[float] = None
    weighted_total: float = 0.0


class MatchItem(BaseModel):
    submission_id: int
    title: str
    problem_stmt: str
    proposed_soln: Optional[str] = None
    objectives: Optional[str] = None
    methodology: Optional[str] = None
    key_features: Optional[str] = None
    technologies: Optional[str] = None
    keywords: Optional[str] = None
    expected_outcomes: Optional[str] = None
    department_name: Optional[str] = None
    department_code: Optional[str] = None
    section_name: Optional[str] = None
    academic_year: Optional[str] = None
    compared_record_type: Optional[str] = "Approved Project"  # "Approved Project" | "Active Proposal Under Review"
    similarity_score: float          # 0.0 → 1.0
    similarity_percent: str          # "78.5%"
    breakdown: Optional[SectionScoreBreakdown] = None
    similar_aspects: Optional[List[str]] = None
    differing_aspects: Optional[List[str]] = None


class SimilarityResult(BaseModel):
    submission_id: int
    department_code: Optional[str] = None
    top_score: float
    top_score_percent: str
    verdict: str                     # "unique" | "similar" | "rejected_by_ai" | "insufficient_data"
    verdict_label: str
    top_matches: List[MatchItem]
    candidates_count: int = 0
    is_insufficient_data: bool = False
    llm_explanation: Optional[str] = None
    suggestions: Optional[str] = None
    disclaimer: str = (
        "Note: AI similarity score reflects semantic alignment of project proposals across the department. "
        "Final approval decision remains with the faculty."
    )


# ─────────────────────────────────────────────
# 5. FACULTY REVIEWS & DECISIONS
# ─────────────────────────────────────────────

class FacultyDecision(BaseModel):
    decision: str           # "approved" | "rejected" | "revision_requested"
    comments: Optional[str] = None


class ReviewOut(BaseModel):
    id: int
    submission_id: int
    faculty_id: int
    faculty_name: Optional[str] = None
    decision: str
    comments: Optional[str] = None
    reviewed_at: datetime

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────
# 6. HOD & STATS
# ─────────────────────────────────────────────

class DepartmentStats(BaseModel):
    department_id: int
    department_name: str
    department_code: str
    total_students: int
    total_faculty: int
    total_sections: int
    total_submissions: int
    waiting_review: int
    under_review: int
    approved: int
    rejected: int


class MessageResponse(BaseModel):
    message: str
    data: Optional[Dict[str, Any]] = None
