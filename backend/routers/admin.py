"""
routers/admin.py
────────────────
Comprehensive College Administration Router:
  - Department & Section dynamic CRUD
  - Student & Faculty management and assignments
  - College-wide and department-wise analytics
  - FIFO Queue monitoring
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from core.dependencies import require_admin
from database import get_db
from models import Department, FacultyProfile, FacultySection, Project, Section, Student, UnderReviewProject, User
from schemas import (
    CollegeStats,
    DepartmentCreate,
    DepartmentOut,
    DepartmentStats,
    DepartmentUpdate,
    FacultyAssignmentRequest,
    MessageResponse,
    SectionCreate,
    SectionOut,
    SectionUpdate,
    StudentTransferRequest,
    SubmissionOut,
)
from routers.submissions import format_submission_response

router = APIRouter(prefix="/admin", tags=["Admin Dashboard"])


# ─────────────────────────────────────────────
# 1. DEPARTMENTS
# ─────────────────────────────────────────────

@router.get("/departments", response_model=List[DepartmentOut])
def list_departments(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """List all college departments including active & inactive with their sections."""
    departments = db.query(Department).order_by(Department.department_name.asc()).all()
    return departments


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Create a new college department. Prevents duplicate code or name."""
    name_clean = payload.department_name.strip()
    code_clean = payload.department_code.strip().upper()

    if db.query(Department).filter(Department.department_code == code_clean).first():
        raise HTTPException(status_code=400, detail=f"Department code '{code_clean}' already exists.")

    if db.query(Department).filter(Department.department_name == name_clean).first():
        raise HTTPException(status_code=400, detail=f"Department name '{name_clean}' already exists.")

    dept = Department(
        department_name=name_clean,
        department_code=code_clean,
        description=payload.description.strip() if payload.description else None,
        is_active=payload.is_active,
    )
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


@router.put("/departments/{department_id}", response_model=DepartmentOut)
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Update department details."""
    dept = db.query(Department).filter(Department.id == department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")

    if payload.department_name is not None:
        dept.department_name = payload.department_name.strip()
    if payload.department_code is not None:
        dept.department_code = payload.department_code.strip().upper()
    if payload.description is not None:
        dept.description = payload.description.strip()
    if payload.is_active is not None:
        dept.is_active = payload.is_active

    db.commit()
    db.refresh(dept)
    return dept


@router.post("/departments/{department_id}/toggle-active", response_model=MessageResponse)
def toggle_department_status(
    department_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Safely activates or deactivates a department without deleting records."""
    dept = db.query(Department).filter(Department.id == department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")

    dept.is_active = not dept.is_active
    db.commit()
    state = "activated" if dept.is_active else "deactivated"
    return {"message": f"Department '{dept.department_code}' has been {state}."}


# ─────────────────────────────────────────────
# 2. SECTIONS
# ─────────────────────────────────────────────

@router.get("/sections", response_model=List[SectionOut])
def list_sections(
    department_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """List sections, optionally filtered by department."""
    query = db.query(Section)
    if department_id:
        query = query.filter(Section.department_id == department_id)
    return query.order_by(Section.section_name.asc()).all()


@router.post("/sections", response_model=SectionOut, status_code=status.HTTP_201_CREATED)
def create_section(
    payload: SectionCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """
    Creates a new section under a department.
    Enforces uniqueness of (department_id, section_name, academic_year, semester).
    """
    dept = db.query(Department).filter(Department.id == payload.department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")

    sec_name = payload.section_name.strip()
    year = payload.academic_year.strip()
    sem = payload.semester.strip()

    duplicate = (
        db.query(Section)
        .filter(
            Section.department_id == dept.id,
            Section.section_name == sec_name,
            Section.academic_year == year,
            Section.semester == sem,
        )
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=400,
            detail=f"Section '{sec_name}' already exists in department {dept.department_code} for {year} (Sem {sem}).",
        )

    sec = Section(
        department_id=dept.id,
        section_name=sec_name,
        academic_year=year,
        semester=sem,
        is_active=payload.is_active,
    )
    db.add(sec)
    db.commit()
    db.refresh(sec)
    return sec


@router.put("/sections/{section_id}", response_model=SectionOut)
def update_section(
    section_id: int,
    payload: SectionUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Update section name, year, semester, or active state."""
    sec = db.query(Section).filter(Section.id == section_id).first()
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")

    if payload.section_name is not None:
        sec.section_name = payload.section_name.strip()
    if payload.academic_year is not None:
        sec.academic_year = payload.academic_year.strip()
    if payload.semester is not None:
        sec.semester = payload.semester.strip()
    if payload.is_active is not None:
        sec.is_active = payload.is_active

    db.commit()
    db.refresh(sec)
    return sec


@router.post("/sections/{section_id}/toggle-active", response_model=MessageResponse)
def toggle_section_status(
    section_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Safely activates or deactivates a section."""
    sec = db.query(Section).filter(Section.id == section_id).first()
    if not sec:
        raise HTTPException(status_code=404, detail="Section not found.")

    sec.is_active = not sec.is_active
    db.commit()
    state = "activated" if sec.is_active else "deactivated"
    return {"message": f"Section '{sec.section_name}' has been {state}."}


# ─────────────────────────────────────────────
# 3. STUDENTS MANAGEMENT
# ─────────────────────────────────────────────

@router.get("/students")
def list_all_students(
    department_id: Optional[int] = None,
    section_id: Optional[int] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """
    Returns all registered students with their Department, Section,
    active proposals, and approved project status.
    """
    query = (
        db.query(Student, Department)
        .join(Department, Student.dept_id == Department.id)
    )

    if department_id:
        query = query.filter(Student.dept_id == department_id)
    if section_id:
        sec = db.query(Section).filter(Section.id == section_id).first()
        if sec:
            query = query.filter(Student.section == sec.section_name)
    if search:
        search_fmt = f"%{search.strip()}%"
        query = query.filter(
            (Student.name.ilike(search_fmt))
            | (Student.email.ilike(search_fmt))
            | (Student.usn.ilike(search_fmt))
        )

    results = []
    for student, dept in query.order_by(Student.student_id.asc()).all():
        approved_project = student.approved_project
        pending_count = (
            db.query(UnderReviewProject)
            .filter(UnderReviewProject.student_usn == student.usn)
            .count()
        )
        total_subs = pending_count + (1 if approved_project else 0)

        # Lookup section id
        sec = db.query(Section).filter(Section.department_id == dept.id, Section.section_name == student.section).first()

        results.append({
            "user_id": student.student_id,
            "student_id": student.student_id,
            "name": student.name,
            "email": student.email,
            "usn": student.usn,
            "department_id": dept.id,
            "department_name": dept.department_name,
            "department_code": dept.department_code,
            "section_id": sec.id if sec else None,
            "section_name": student.section,
            "academic_year": student.academic_year,
            "semester": student.semester,
            "is_active": True,
            "is_verified": True,
            "total_submissions": total_subs,
            "has_approved_project": approved_project is not None,
            "approved_project_title": approved_project.project_title if approved_project else None,
            "approved_project_id": approved_project.project_id if approved_project else None,
        })
    return results


@router.post("/students/{user_id}/transfer-section", response_model=MessageResponse)
def transfer_student_section(
    user_id: int,
    payload: StudentTransferRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """
    Admin-authorized section transfer:
    Updates student's active profile while preserving historical submission records.
    """
    student = db.query(Student).filter(Student.student_id == user_id).first()
    if not student:
        user = db.query(User).filter(User.id == user_id).first()
        if user and user.usn:
            student = db.query(Student).filter(Student.usn == user.usn).first()

    if not student:
        raise HTTPException(status_code=404, detail="Student record not found.")

    new_sec = db.query(Section).filter(Section.id == payload.new_section_id).first()
    if not new_sec:
        raise HTTPException(status_code=404, detail="Target section not found.")

    old_sec_name = student.section
    student.section = new_sec.section_name
    student.dept_id = new_sec.department_id
    db.commit()

    return {
        "message": f"Student transferred from {old_sec_name} to {new_sec.section_name}. Historical submissions remain bound to original sections."
    }


# ─────────────────────────────────────────────
# 4. FACULTY MANAGEMENT
# ─────────────────────────────────────────────

@router.get("/faculty")
def list_all_faculty(
    department_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Returns all faculty members, departments, and assigned sections."""
    query = (
        db.query(User, FacultyProfile, Department)
        .join(FacultyProfile, FacultyProfile.user_id == User.id)
        .join(Department, FacultyProfile.department_id == Department.id)
        .filter(User.role == "faculty")
    )

    if department_id:
        query = query.filter(FacultyProfile.department_id == department_id)

    results = []
    for user, profile, dept in query.all():
        assigned_secs = [
            {"id": a.section.id, "section_name": a.section.section_name}
            for a in profile.assigned_sections
            if a.section
        ]
        results.append({
            "user_id": user.id,
            "profile_id": profile.id,
            "name": user.name,
            "email": user.email,
            "faculty_id": profile.faculty_id,
            "department_id": dept.id,
            "department_name": dept.department_name,
            "department_code": dept.department_code,
            "permission_level": profile.permission_level,
            "assigned_sections": assigned_secs,
            "is_active": user.is_active,
        })
    return results


@router.post("/faculty/{user_id}/assign", response_model=MessageResponse)
def assign_faculty_permissions(
    user_id: int,
    payload: FacultyAssignmentRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """
    Assigns department, permission level (department vs section),
    and specific sections to a faculty member.
    """
    profile = db.query(FacultyProfile).filter(FacultyProfile.user_id == user_id).first()
    if not profile:
        raise HTTPException(status_code=404, detail="Faculty profile not found.")

    target_dept = db.query(Department).filter(Department.id == payload.department_id).first()
    if not target_dept:
        raise HTTPException(status_code=404, detail="Department not found.")

    profile.department_id = target_dept.id
    profile.permission_level = payload.permission_level if payload.permission_level in ("department", "section") else "department"

    # Re-assign sections
    db.query(FacultySection).filter(FacultySection.faculty_profile_id == profile.id).delete()
    if profile.permission_level == "section" and payload.section_ids:
        for s_id in payload.section_ids:
            sec = db.query(Section).filter(Section.id == s_id, Section.department_id == target_dept.id).first()
            if sec:
                assignment = FacultySection(faculty_profile_id=profile.id, section_id=sec.id)
                db.add(assignment)

    db.commit()
    return {"message": f"Permissions updated successfully for Prof. {profile.user.name} in {target_dept.department_code}."}


@router.post("/users/{user_id}/toggle-active", response_model=MessageResponse)
def toggle_user_active(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Safely activates or deactivates any student or faculty account."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.role == "admin":
        raise HTTPException(status_code=400, detail="Cannot deactivate the system admin account.")

    user.is_active = not user.is_active
    db.commit()
    state = "activated" if user.is_active else "deactivated"
    return {"message": f"Account for {user.name} ({user.email}) has been {state}."}


# ─────────────────────────────────────────────
# 5. ALL SUBMISSIONS & FIFO QUEUES
# ─────────────────────────────────────────────

@router.get("/submissions", response_model=List[SubmissionOut])
def list_all_submissions_admin(
    department_id: Optional[int] = None,
    section_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    academic_year: Optional[str] = None,
    semester: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """College-wide view of all student submissions and approved projects with multi-level filtering."""
    results = []
    sec = db.query(Section).filter(Section.id == section_id).first() if section_id else None

    # 1. Query approved projects if status is approved or no specific filter
    if not status_filter or status_filter == "approved":
        p_query = db.query(Project)
        if department_id:
            p_query = p_query.filter(Project.dept_id == department_id)
        if sec:
            p_query = p_query.filter(Project.section == sec.section_name)
        if academic_year:
            p_query = p_query.filter(Project.academic_year == academic_year)
        if semester:
            p_query = p_query.filter(Project.semester == semester)
        results.extend([format_submission_response(p, db) for p in p_query.order_by(Project.approval_date.desc()).all()])

    # 2. Query under review projects if status is not 'approved'
    if status_filter != "approved":
        u_query = db.query(UnderReviewProject)
        if department_id:
            u_query = u_query.filter(UnderReviewProject.dept_id == department_id)
        if sec:
            u_query = u_query.filter(UnderReviewProject.section == sec.section_name)
        if status_filter:
            u_query = u_query.filter(UnderReviewProject.status == status_filter)
        if academic_year:
            u_query = u_query.filter(UnderReviewProject.academic_year == academic_year)
        if semester:
            u_query = u_query.filter(UnderReviewProject.semester == semester)
        results.extend([format_submission_response(u, db) for u in u_query.order_by(UnderReviewProject.submission_date.desc()).all()])

    return results


@router.get("/queues")
def get_all_department_queues(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """
    Monitors FIFO queues for all departments across the college.
    """
    departments = db.query(Department).filter(Department.is_active == True).all()
    queues = []

    for d in departments:
        pending_subs = (
            db.query(UnderReviewProject)
            .filter(
                UnderReviewProject.dept_id == d.id,
                UnderReviewProject.status.in_(["submitted", "waiting_review", "under_review"]),
            )
            .order_by(UnderReviewProject.submission_date.asc(), UnderReviewProject.review_project_id.asc())
            .all()
        )
        queues.append({
            "department_id": d.id,
            "department_name": d.department_name,
            "department_code": d.department_code,
            "queue_depth": len(pending_subs),
            "proposals": [format_submission_response(s, db) for s in pending_subs],
        })
    return queues


# ─────────────────────────────────────────────
# 6. COLLEGE & DEPARTMENT STATISTICS
# ─────────────────────────────────────────────

@router.get("/stats", response_model=CollegeStats)
def get_college_analytics(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """
    College-wide statistics with drilldown to each department.
    """
    tot_depts = db.query(Department).count()
    tot_secs = db.query(Section).count()
    tot_students = db.query(Student).count()
    tot_faculty = db.query(User).filter(User.role == "faculty").count()

    tot_approved = db.query(Project).count()
    tot_under_rev = db.query(UnderReviewProject).count()
    tot_subs = tot_approved + tot_under_rev

    waiting = db.query(UnderReviewProject).filter(UnderReviewProject.status.in_(["submitted", "waiting_review"])).count()
    under_rev = db.query(UnderReviewProject).filter(UnderReviewProject.status == "under_review").count()
    approved = tot_approved
    rejected = db.query(UnderReviewProject).filter(UnderReviewProject.status.in_(["rejected", "rejected_by_ai", "rejected_by_faculty"])).count()

    dept_stats_list: List[DepartmentStats] = []
    departments = db.query(Department).all()

    for d in departments:
        d_approved = db.query(Project).filter(Project.dept_id == d.id).count()
        d_under_rev = db.query(UnderReviewProject).filter(UnderReviewProject.dept_id == d.id)
        d_students = db.query(Student).filter(Student.dept_id == d.id).count()
        d_faculty = db.query(FacultyProfile).filter(FacultyProfile.department_id == d.id).count()
        d_secs = db.query(Section).filter(Section.department_id == d.id).count()
        d_total_subs = d_approved + d_under_rev.count()

        dept_stats_list.append(
            DepartmentStats(
                department_id=d.id,
                department_name=d.department_name,
                department_code=d.department_code,
                total_students=d_students,
                total_faculty=d_faculty,
                total_sections=d_secs,
                total_submissions=d_total_subs,
                waiting_review=d_under_rev.filter(UnderReviewProject.status.in_(["submitted", "waiting_review"])).count(),
                under_review=d_under_rev.filter(UnderReviewProject.status == "under_review").count(),
                approved=d_approved,
                rejected=d_under_rev.filter(UnderReviewProject.status.in_(["rejected", "rejected_by_ai", "rejected_by_faculty"])).count(),
            )
        )

    return CollegeStats(
        total_departments=tot_depts,
        total_sections=tot_secs,
        total_students=tot_students,
        total_faculty=tot_faculty,
        total_submissions=tot_subs,
        waiting_review=waiting,
        under_review=under_rev,
        approved=approved,
        rejected=rejected,
        departments=dept_stats_list,
    )
