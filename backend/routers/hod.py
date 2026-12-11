"""
routers/hod.py
──────────────
Dedicated HOD (Head of Department) Router:
  - Accessible ONLY to authenticated HODs (require_hod)
  - Strict department isolation: HOD can only see information belonging to their assigned department
  - Endpoints:
      GET  /hod/students    → View all students in the HOD's department
      GET  /hod/faculty     → View all faculty members in the HOD's department
      GET  /hod/projects    → View all proposals (pending, approved, rejected) in department
      GET  /hod/queues      → Monitor live FIFO queue for the department
      GET  /hod/reviews     → Audit faculty review activities and decisions
      GET  /hod/stats       → Comprehensive department statistics & metrics
      POST /hod/faculty/{id}/assign → Assign section permissions to department faculty
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from core.dependencies import get_current_user, require_hod
from database import get_db
from models import (
    Department,
    Faculty,
    FacultyReview,
    HOD,
    Project,
    Section,
    Student,
    UnderReviewProject,
)
from schemas import (
    DepartmentStats,
    MessageResponse,
    ReviewOut,
    SubmissionOut,
)
from routers.submissions import format_submission_response

router = APIRouter(prefix="/hod", tags=["HOD Dashboard"])


@router.get("/students")
def get_department_students(
    section_name: Optional[str] = Query(None, description="Filter by section name"),
    search: Optional[str] = Query(None, description="Search by name, email, or USN"),
    db: Session = Depends(get_db),
    current_hod: HOD = Depends(require_hod),
):
    """
    Returns all students enrolled in the HOD's department.
    HOD CANNOT access students from another department.
    """
    dept_id = current_hod.dept_id
    query = db.query(Student).filter(Student.dept_id == dept_id)

    if section_name:
        query = query.filter(Student.section == section_name.strip())

    if search:
        search_fmt = f"%{search.strip()}%"
        query = query.filter(
            (Student.name.ilike(search_fmt))
            | (Student.email.ilike(search_fmt))
            | (Student.usn.ilike(search_fmt))
        )

    students = query.order_by(Student.usn.asc()).all()
    results = []

    for s in students:
        approved_proj = s.approved_project
        pending_count = (
            db.query(UnderReviewProject)
            .filter(UnderReviewProject.student_usn == s.usn)
            .count()
        )
        results.append({
            "student_id": s.student_id,
            "usn": s.usn,
            "name": s.name,
            "email": s.email,
            "section": s.section,
            "academic_year": s.academic_year,
            "semester": s.semester,
            "has_approved_project": approved_proj is not None,
            "approved_project_id": approved_proj.project_id if approved_proj else None,
            "approved_project_title": approved_proj.project_title if approved_proj else None,
            "pending_proposals_count": pending_count,
            "created_at": s.created_at,
        })

    return results


@router.get("/faculty")
def get_department_faculty(
    db: Session = Depends(get_db),
    current_hod: HOD = Depends(require_hod),
):
    """
    Returns all faculty members employed in the HOD's department.
    """
    dept_id = current_hod.dept_id
    faculty_list = db.query(Faculty).filter(Faculty.dept_id == dept_id).order_by(Faculty.name.asc()).all()

    results = []
    for f in faculty_list:
        review_count = db.query(FacultyReview).filter(FacultyReview.faculty_id == f.faculty_id).count()
        results.append({
            "faculty_id": f.faculty_id,
            "faculty_code": f.faculty_code,
            "name": f.name,
            "email": f.email,
            "permission_level": f.permission_level,
            "assigned_sections": f.assigned_sections,
            "is_active": f.is_active,
            "total_reviews_completed": review_count,
            "created_at": f.created_at,
        })
    return results


@router.post("/faculty/{faculty_id}/assign", response_model=MessageResponse)
def assign_faculty_sections(
    faculty_id: int,
    permission_level: str = Query(..., description="'department' or 'section'"),
    assigned_sections: Optional[str] = Query("", description="Comma-separated sections e.g. 'CSE-A,CSE-B'"),
    db: Session = Depends(get_db),
    current_hod: HOD = Depends(require_hod),
):
    """
    HOD can assign or update section permissions for faculty within their department.
    """
    faculty = db.query(Faculty).filter(Faculty.faculty_id == faculty_id, Faculty.dept_id == current_hod.dept_id).first()
    if not faculty:
        raise HTTPException(status_code=404, detail="Faculty member not found in your department.")

    if permission_level not in ("department", "section"):
        raise HTTPException(status_code=400, detail="Invalid permission level. Must be 'department' or 'section'.")

    faculty.permission_level = permission_level
    faculty.assigned_sections = assigned_sections or ""
    db.commit()

    return {"message": f"Permissions updated for Prof. {faculty.name} ({faculty.permission_level})."}


@router.get("/projects", response_model=List[SubmissionOut])
def get_all_department_projects(
    status_filter: Optional[str] = Query(None, description="Filter by status (e.g. 'approved', 'waiting_review', 'rejected_by_ai')"),
    section_name: Optional[str] = Query(None, description="Filter by section"),
    db: Session = Depends(get_db),
    current_hod: HOD = Depends(require_hod),
):
    """
    Comprehensive department project view:
    Returns all proposals across all sections of the HOD's department.
    """
    dept_id = current_hod.dept_id
    results = []

    # 1. Approved projects from `projects`
    if not status_filter or status_filter == "approved":
        p_q = db.query(Project).filter(Project.dept_id == dept_id)
        if section_name:
            p_q = p_q.filter(Project.section == section_name.strip())
        results.extend([format_submission_response(p, db) for p in p_q.order_by(Project.approval_date.desc()).all()])

    # 2. Under review proposals from `under_review_projects`
    if status_filter != "approved":
        u_q = db.query(UnderReviewProject).filter(UnderReviewProject.dept_id == dept_id)
        if section_name:
            u_q = u_q.filter(UnderReviewProject.section == section_name.strip())
        if status_filter:
            u_q = u_q.filter(UnderReviewProject.status == status_filter)
        results.extend([format_submission_response(u, db) for u in u_q.order_by(UnderReviewProject.submission_date.desc()).all()])

    return results


@router.get("/queues")
def get_department_fifo_queue(
    db: Session = Depends(get_db),
    current_hod: HOD = Depends(require_hod),
):
    """
    Live monitoring of the department's FIFO approval queue.
    """
    dept_id = current_hod.dept_id
    pending = (
        db.query(UnderReviewProject)
        .filter(
            UnderReviewProject.dept_id == dept_id,
            UnderReviewProject.status.in_(["submitted", "waiting_review", "under_review"]),
        )
        .order_by(UnderReviewProject.submission_date.asc(), UnderReviewProject.review_project_id.asc())
        .all()
    )

    return {
        "department_id": dept_id,
        "queue_depth": len(pending),
        "proposals": [format_submission_response(p, db) for p in pending],
    }


@router.get("/reviews")
def get_department_faculty_review_activities(
    db: Session = Depends(get_db),
    current_hod: HOD = Depends(require_hod),
):
    """
    Audit log of all faculty review activities and decisions within the department.
    """
    dept_id = current_hod.dept_id
    reviews = (
        db.query(FacultyReview)
        .join(Faculty, Faculty.faculty_id == FacultyReview.faculty_id)
        .filter(Faculty.dept_id == dept_id)
        .order_by(FacultyReview.reviewed_at.desc())
        .all()
    )

    results = []
    for r in reviews:
        proj_title = "Unknown"
        if r.project:
            proj_title = r.project.project_title
        elif r.under_review_project:
            proj_title = r.under_review_project.project_title

        results.append({
            "review_id": r.id,
            "faculty_name": r.faculty.name if r.faculty else "Unknown",
            "faculty_code": r.faculty.faculty_code if r.faculty else "N/A",
            "decision": r.decision,
            "comments": r.comments,
            "reviewed_at": r.reviewed_at,
            "project_title": proj_title,
        })
    return results


@router.get("/stats", response_model=DepartmentStats)
def get_department_statistics(
    db: Session = Depends(get_db),
    current_hod: HOD = Depends(require_hod),
):
    """
    Aggregated statistical summary for the HOD's department.
    """
    dept_id = current_hod.dept_id
    dept = db.query(Department).filter(Department.id == dept_id).first()

    total_students = db.query(Student).filter(Student.dept_id == dept_id).count()
    total_faculty = db.query(Faculty).filter(Faculty.dept_id == dept_id).count()
    total_sections = db.query(Section).filter(Section.department_id == dept_id).count()

    approved_count = db.query(Project).filter(Project.dept_id == dept_id).count()
    u_query = db.query(UnderReviewProject).filter(UnderReviewProject.dept_id == dept_id)

    waiting_count = u_query.filter(UnderReviewProject.status.in_(["submitted", "waiting_review"])).count()
    under_rev_count = u_query.filter(UnderReviewProject.status == "under_review").count()
    rejected_count = u_query.filter(UnderReviewProject.status.in_(["rejected", "rejected_by_ai", "rejected_by_faculty"])).count()

    total_submissions = approved_count + u_query.count()

    return DepartmentStats(
        department_id=dept_id,
        department_name=dept.department_name if dept else "N/A",
        department_code=dept.department_code if dept else "CSE",
        total_students=total_students,
        total_faculty=total_faculty,
        total_sections=total_sections,
        total_submissions=total_submissions,
        waiting_review=waiting_count,
        under_review=under_rev_count,
        approved=approved_count,
        rejected=rejected_count,
    )
