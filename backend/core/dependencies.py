"""
core/dependencies.py
─────────────────────
FastAPI dependencies for JWT authentication and Department/Section-aware RBAC.
Validates independent Student, Faculty, and HOD accounts from their respective tables.
"""

from typing import List, Optional
from fastapi import Depends, Header, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from core.security import decode_access_token
from database import get_db
from models import Department, Faculty, HOD, Project, Section, Student, UnderReviewProject

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/student/login")


def authenticate_user_from_token(token_str: str, db: Session):
    """Decodes token string and returns the authenticated user object or None."""
    payload = decode_access_token(token_str)
    if not payload:
        return None

    user_id = payload.get("sub")
    role = payload.get("role")
    if user_id is None or role is None:
        return None

    user = None
    if role == "student":
        user = db.query(Student).filter(Student.student_id == int(user_id)).first()
        if user:
            setattr(user, "role", "student")
            setattr(user, "id", user.student_id)
    elif role == "faculty":
        user = db.query(Faculty).filter(Faculty.faculty_id == int(user_id)).first()
        if user:
            setattr(user, "role", "faculty")
            setattr(user, "id", user.faculty_id)
    elif role == "hod":
        user = db.query(HOD).filter(HOD.hod_id == int(user_id)).first()
        if user:
            setattr(user, "role", "hod")
            setattr(user, "id", user.hod_id)

    if not user or (hasattr(user, "is_active") and not user.is_active):
        return None

    return user


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
):
    """
    Decodes JWT, verifies expiration, and checks that the account is active
    in its corresponding table (students, faculty, or hods).
    """
    user = authenticate_user_from_token(token, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid token. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_user_flexible(
    authorization: Optional[str] = Header(None),
    token: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Authenticates user from either:
    1. 'Authorization: Bearer <token>' HTTP header
    2. '?token=<token>' URL query parameter (enables direct browser tab opening / iframe / new tab viewing)
    """
    raw_token = None
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
    elif token:
        raw_token = token.strip()

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required via Authorization header or token query parameter.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = authenticate_user_from_token(raw_token, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid token. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_student(current_user = Depends(get_current_user)):
    """Allow only active student accounts."""
    if current_user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Student portal authentication required.",
        )
    return current_user


def require_faculty(current_user = Depends(get_current_user)):
    """Allow active faculty and HOD accounts."""
    if current_user.role not in ("faculty", "hod"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. Faculty or HOD credentials required.",
        )
    return current_user


def require_hod(current_user = Depends(get_current_user)):
    """Allow ONLY active Head of Department (HOD) accounts."""
    if current_user.role != "hod":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. HOD role required. Faculty members cannot access the HOD portal.",
        )
    return current_user


def verify_faculty_submission_access(
    faculty_user,
    submission,
    db: Session,
) -> None:
    """
    Enforces Department & Section isolation rules for faculty & HOD:
    - HOD: Has access to ALL sections in their assigned department. Cannot view another department.
    - Department-level faculty: Can access ALL sections in their assigned department.
    - Section-level faculty: Can access ONLY sections explicitly assigned to them.
    - Faculty CANNOT access submissions from another department under any circumstance.
    """
    # 1. Department Boundary Check
    sub_dept = getattr(submission, "dept_id", None)
    if sub_dept and sub_dept != faculty_user.dept_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. You are not authorized to view proposals from another department.",
        )

    # 2. HOD has department-wide authority over all sections
    if faculty_user.role == "hod":
        return

    # 3. Section Boundary Check for Section-level faculty
    if getattr(faculty_user, "permission_level", "department") == "section":
        assigned_raw = getattr(faculty_user, "assigned_sections", "") or ""
        assigned_secs = [s.strip().upper() for s in assigned_raw.split(",") if s.strip()]

        sub_sec = (getattr(submission, "section", "") or "").strip().upper()
        if sub_sec not in assigned_secs:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. You are assigned to sections ({assigned_raw}) and cannot access section '{sub_sec}'.",
            )
