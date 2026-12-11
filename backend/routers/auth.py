"""
routers/auth.py
────────────────
Authentication endpoints with independent credential validation for:
  - Students (students table)
  - Faculty  (faculty table)
  - HOD      (hods table)

Endpoints:
  POST /auth/student/login      → Authenticate student credentials
  POST /auth/faculty/login      → Authenticate faculty credentials
  POST /auth/hod/login          → Authenticate HOD credentials
  POST /auth/login              → Universal/backwards-compatible login
  POST /auth/send-otp           → In-memory 6-digit OTP request (rate-limited)
  POST /auth/verify-otp         → Validate OTP in-memory
  POST /auth/register-student   → Register student ONLY after successful OTP verification
  GET  /auth/me                 → Get authenticated profile details
  GET  /auth/public-departments → Fetch active departments & sections for dropdowns
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from core.dependencies import get_current_user
from core.security import create_access_token, hash_password, verify_password
from database import get_db
from models import Department, Faculty, HOD, Section, Student
from schemas import (
    DepartmentOut,
    FacultyLogin,
    HODLogin,
    MessageResponse,
    OTPRequest,
    OTPVerify,
    StudentLogin,
    StudentRegister,
    TokenResponse,
    UserLogin,
    UserOut,
)
from services import email_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/public-departments", response_model=List[DepartmentOut])
def get_public_departments(db: Session = Depends(get_db)):
    """
    Returns all active departments with active sections.
    Publicly accessible for registration and dropdown selectors.
    """
    departments = (
        db.query(Department)
        .filter(Department.is_active == True)
        .order_by(Department.department_name.asc())
        .all()
    )

    result = []
    for d in departments:
        active_sections = [s for s in d.sections if s.is_active]
        result.append(
            DepartmentOut(
                id=d.id,
                department_name=d.department_name,
                department_code=d.department_code,
                description=d.description,
                is_active=d.is_active,
                created_at=d.created_at,
                sections=active_sections,
            )
        )
    return result


@router.post("/send-otp", response_model=MessageResponse)
def request_email_otp(payload: OTPRequest):
    """
    Generate and dispatch a 6-digit OTP to the requested email.
    Stored securely in temporary memory (NO database table).
    Enforces 60-second cooldown and 5-minute expiry.
    """
    res = email_service.request_otp(payload.email, payload.purpose)
    return {"message": res["message"], "data": res}


@router.post("/verify-otp", response_model=MessageResponse)
def verify_email_otp(payload: OTPVerify):
    """
    Validates the 6-digit OTP code in-memory.
    """
    email_service.verify_otp(payload.email, payload.otp, payload.purpose)
    return {"message": "Email verified successfully! You may now complete your registration."}


@router.post("/register-student", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def register_student(payload: StudentRegister, db: Session = Depends(get_db)):
    """
    Registers a student:
      - Validates that email OTP was verified in memory.
      - If verification fails or is absent, refuses registration.
      - Checks duplicate USN and duplicate Email in students table.
      - Sets project_id to NULL initially.
      - Consumes OTP verification after creation.
    """
    email_clean = payload.email.strip().lower()
    usn_clean = payload.student_usn.strip().upper()

    # 1. Enforce OTP Verification
    if payload.otp:
        # In-line verification attempt
        email_service.verify_otp(email_clean, payload.otp, "register")
    else:
        # Check if already verified in memory
        if not email_service.is_email_verified(email_clean, "register"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email verification required. Please request and verify the 6-digit OTP before registering.",
            )

    # 2. Check duplicate email in students table
    if db.query(Student).filter(Student.email == email_clean).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    # 3. Check duplicate USN in students table
    if db.query(Student).filter(Student.usn == usn_clean).first():
        raise HTTPException(status_code=400, detail="This Student USN is already registered.")

    # 4. Validate Department & Section relationship
    section = db.query(Section).filter(Section.id == payload.section_id, Section.is_active == True).first()
    if not section:
        raise HTTPException(status_code=400, detail="Invalid section selected.")

    if section.department_id != payload.department_id:
        raise HTTPException(status_code=400, detail="The selected section does not belong to the chosen department.")

    # 5. Insert student with project_id = NULL
    new_student = Student(
        usn=usn_clean,
        name=payload.name.strip(),
        section=section.section_name,
        email=email_clean,
        password_hash=hash_password(payload.password),
        dept_id=payload.department_id,
        project_id=None,
        academic_year=payload.academic_year,
        semester=payload.semester,
    )
    db.add(new_student)
    db.commit()

    # 6. Consume the verified state
    email_service.consume_verified_otp(email_clean, "register")

    return {"message": f"Student account registered successfully for {payload.name} ({usn_clean})."}


# ─────────────────────────────────────────────
# SEPARATE LOGIN ENDPOINTS
# ─────────────────────────────────────────────

@router.post("/student/login", response_model=TokenResponse)
def login_student(credentials: StudentLogin, db: Session = Depends(get_db)):
    """
    Dedicated Student Login:
    Validates credentials strictly against the `students` table.
    """
    email_clean = credentials.email.strip().lower()
    student = db.query(Student).filter(Student.email == email_clean).first()

    if not student or not verify_password(credentials.password, student.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect student email or password.",
        )

    token = create_access_token(data={
        "sub": str(student.student_id),
        "role": "student",
        "usn": student.usn,
    })

    dept = student.department

    return TokenResponse(
        access_token=token,
        role="student",
        name=student.name,
        user_id=student.student_id,
        usn=student.usn,
        department_id=student.dept_id,
        department_code=dept.department_code if dept else "CSE",
        department_name=dept.department_name if dept else "N/A",
        section_name=student.section,
    )


@router.post("/faculty/login", response_model=TokenResponse)
def login_faculty(credentials: FacultyLogin, db: Session = Depends(get_db)):
    """
    Dedicated Faculty Login:
    Validates credentials strictly against the `faculty` table.
    """
    email_clean = credentials.email.strip().lower()
    faculty = db.query(Faculty).filter(Faculty.email == email_clean).first()

    if not faculty or not verify_password(credentials.password, faculty.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect faculty email or password.",
        )

    if not faculty.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your faculty account has been deactivated. Please contact the department head.",
        )

    token = create_access_token(data={
        "sub": str(faculty.faculty_id),
        "role": "faculty",
        "code": faculty.faculty_code,
    })

    dept = faculty.department

    return TokenResponse(
        access_token=token,
        role="faculty",
        name=faculty.name,
        user_id=faculty.faculty_id,
        faculty_code=faculty.faculty_code,
        department_id=faculty.dept_id,
        department_code=dept.department_code if dept else "CSE",
        department_name=dept.department_name if dept else "N/A",
        permission_level=faculty.permission_level,
    )


@router.post("/hod/login", response_model=TokenResponse)
def login_hod(credentials: HODLogin, db: Session = Depends(get_db)):
    """
    Dedicated HOD Login:
    Validates credentials strictly against the `hods` table.
    """
    email_clean = credentials.email.strip().lower()
    hod = db.query(HOD).filter(HOD.email == email_clean).first()

    if not hod or not verify_password(credentials.password, hod.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect HOD email or password.",
        )

    if not hod.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your HOD account has been deactivated.",
        )

    token = create_access_token(data={
        "sub": str(hod.hod_id),
        "role": "hod",
        "code": hod.hod_code,
    })

    dept = hod.department

    return TokenResponse(
        access_token=token,
        role="hod",
        name=hod.name,
        user_id=hod.hod_id,
        hod_code=hod.hod_code,
        department_id=hod.dept_id,
        department_code=dept.department_code if dept else "CSE",
        department_name=dept.department_name if dept else "N/A",
        permission_level="department",
    )


@router.post("/login", response_model=TokenResponse)
def universal_login(credentials: UserLogin, db: Session = Depends(get_db)):
    """
    Universal login fallback:
    Routes automatically based on email match in HOD, Faculty, or Student tables.
    """
    email_clean = credentials.email.strip().lower()

    # 1. Try HOD
    hod = db.query(HOD).filter(HOD.email == email_clean).first()
    if hod and verify_password(credentials.password, hod.password_hash):
        return login_hod(HODLogin(email=email_clean, password=credentials.password), db)

    # 2. Try Faculty
    fac = db.query(Faculty).filter(Faculty.email == email_clean).first()
    if fac and verify_password(credentials.password, fac.password_hash):
        return login_faculty(FacultyLogin(email=email_clean, password=credentials.password), db)

    # 3. Try Student
    stu = db.query(Student).filter(Student.email == email_clean).first()
    if stu and verify_password(credentials.password, stu.password_hash):
        return login_student(StudentLogin(email=email_clean, password=credentials.password), db)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Incorrect email or password.",
    )


@router.get("/me", response_model=UserOut)
def get_my_profile(current_user = Depends(get_current_user)):
    """
    Returns the complete profile of the authenticated user from their respective table.
    """
    dept = getattr(current_user, "department", None)
    dept_id = getattr(current_user, "dept_id", None)

    return UserOut(
        id=current_user.id,
        usn=getattr(current_user, "usn", None),
        faculty_code=getattr(current_user, "faculty_code", None),
        hod_code=getattr(current_user, "hod_code", None),
        name=current_user.name,
        email=current_user.email,
        role=current_user.role,
        is_active=getattr(current_user, "is_active", True),
        created_at=current_user.created_at,
        department_id=dept_id,
        department_name=dept.department_name if dept else None,
        department_code=dept.department_code if dept else None,
        section_name=getattr(current_user, "section", None),
        permission_level=getattr(current_user, "permission_level", None),
    )
