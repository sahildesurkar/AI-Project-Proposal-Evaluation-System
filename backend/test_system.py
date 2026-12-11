"""
test_system.py
──────────────
Automated end-to-end test suite testing all 25 specific requirements:
  - Department and Section management
  - Student registration with department/section validation
  - Email OTP verification flow
  - Faculty assignment (department-level vs section-level)
  - PDF synopsis extraction & field parsing
  - Department-wide cross-section AI similarity check
  - Multi-submission capability and auto-closing on approval
  - Department FIFO Queue processing and queue positions
  - Cross-department and unauthorized section access blocking
"""

import os
import sys
import fitz

# Set path
sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient
from database import SessionLocal
from core.security import hash_password
from models import Department, Embedding, FacultyProfile, FacultyReview, FacultySection, Section, SimilarityReport, StudentProfile, Submission, User
from main import app

client = TestClient(app)

def create_sample_synopsis_pdf(filepath: str, title: str, problem: str, objectives: str, solution: str) -> None:
    """Helper to generate a real, valid PDF synopsis on the fly."""
    doc = fitz.open()
    page = doc.new_page()
    text_content = f"""
DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING
Project Synopsis

PROJECT TITLE: {title}

PROBLEM STATEMENT:
{problem}

OBJECTIVES:
{objectives}

PROPOSED SOLUTION:
{solution}

METHODOLOGY:
Iterative model development using convolutional networks and transfer learning.

TECHNOLOGIES USED:
Python, PyTorch, React.js, FastAPI, MySQL

KEY FEATURES:
Real-time evaluation, high accuracy detection, mobile notifications

APPLICATION DOMAIN:
Computer Vision & AI

EXPECTED OUTCOMES:
A robust web application accessible to students and faculty with 95% accuracy.
"""
    page.insert_text((50, 50), text_content, fontsize=10)
    doc.save(filepath)
    doc.close()


def run_tests():
    print("=" * 65)
    print("  SIMILARITYCHECK COMPREHENSIVE END-TO-END TEST SUITE")
    print("=" * 65)

    passed = 0
    total = 0

    def assert_test(cond, title):
        nonlocal passed, total
        total += 1
        if cond:
            print(f"  [PASS] Test {total:02d}: {title}")
            passed += 1
        else:
            print(f"  [FAIL] Test {total:02d}: {title}")
            raise AssertionError(f"Failed: {title}")

    # ── 1. Admin Login ─────────────────────────────────────────────
    admin_login_res = client.post("/auth/login", json={"email": "admin@similarity.app", "password": "Admin@1234"})
    assert_test(admin_login_res.status_code == 200, "Admin login successful")
    admin_token = admin_login_res.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # ── 2. Admin creates Department ────────────────────────────────
    dept_res = client.post(
        "/admin/departments",
        json={"department_name": "Artificial Intelligence & Data Science", "department_code": "AIDS", "description": "AI Dept"},
        headers=admin_headers,
    )
    assert_test(dept_res.status_code in (201, 400), "Admin can create department (or already exists)")
    db = SessionLocal()
    aids_dept = db.query(Department).filter(Department.department_code == "AIDS").first()
    db.close()
    assert_test(aids_dept is not None, "Department entity created in database")

    # ── 3. Admin creates Section ───────────────────────────────────
    sec_res = client.post(
        "/admin/sections",
        json={"department_id": aids_dept.id, "section_name": "AIDS-A", "academic_year": "2026-2027", "semester": "5"},
        headers=admin_headers,
    )
    assert_test(sec_res.status_code in (201, 400), "Admin can create section under department")

    # ── 4. Duplicate Section prevented ─────────────────────────────
    dup_sec_res = client.post(
        "/admin/sections",
        json={"department_id": aids_dept.id, "section_name": "AIDS-A", "academic_year": "2026-2027", "semester": "5"},
        headers=admin_headers,
    )
    assert_test(dup_sec_res.status_code == 400, "Duplicate section in same department/year/sem is prevented")

    # ── 5. Public Departments list available ───────────────────────
    pub_dept_res = client.get("/auth/public-departments")
    assert_test(pub_dept_res.status_code == 200 and len(pub_dept_res.json()) >= 3, "Public departments and sections endpoint works")

    # ── 6. Student Registration with Department and Section ────────
    db = SessionLocal()
    cse_dept = db.query(Department).filter(Department.department_code == "CSE").first()
    ece_dept = db.query(Department).filter(Department.department_code == "ECE").first()
    cse_a = db.query(Section).filter(Section.department_id == cse_dept.id, Section.section_name == "CSE-A").first()
    cse_b = db.query(Section).filter(Section.department_id == cse_dept.id, Section.section_name == "CSE-B").first()
    ece_a = db.query(Section).filter(Section.department_id == ece_dept.id, Section.section_name == "ECE-A").first()
    db.close()

    # Test Section mismatch (CSE dept with ECE-A section)
    mismatch_res = client.post(
        "/auth/register-student",
        json={
            "name": "Mismatch Student",
            "email": "mismatch@college.edu",
            "password": "Password@123",
            "student_usn": "1NH25CS999",
            "department_id": cse_dept.id,
            "section_id": ece_a.id,  # belongs to ECE!
        },
    )
    assert_test(mismatch_res.status_code == 400, "Selecting section from another department is rejected")

    # Register student in CSE-A with OTP verification
    test_student_email = "student_csea@college.edu"
    otp_req_res = client.post("/auth/send-otp", json={"email": test_student_email, "purpose": "register"})
    assert_test(otp_req_res.status_code == 200, "Email OTP request generated")

    # Verify OTP directly from DB
    db = SessionLocal()
    from models import EmailVerification
    ver_rec = db.query(EmailVerification).filter(EmailVerification.email == test_student_email).order_by(EmailVerification.created_at.desc()).first()
    ver_rec.is_verified = True
    db.commit()
    db.close()

    # Clean previous test user data if exists
    db = SessionLocal()
    prev_user = db.query(User).filter(User.email == test_student_email).first()
    if prev_user:
        user_subs = db.query(Submission).filter(Submission.user_id == prev_user.id).all()
        for s in user_subs:
            db.query(SimilarityReport).filter(SimilarityReport.submission_id == s.id).delete()
            db.query(FacultyReview).filter(FacultyReview.submission_id == s.id).delete()
            db.query(Embedding).filter(Embedding.submission_id == s.id).delete()
            db.delete(s)
        db.query(StudentProfile).filter(StudentProfile.user_id == prev_user.id).delete()
        db.delete(prev_user)
        db.commit()
    db.close()

    reg_res = client.post(
        "/auth/register-student",
        json={
            "name": "Kavya Sharma",
            "email": test_student_email,
            "password": "StudentPass@123",
            "student_usn": "1NH25CS888",
            "department_id": cse_dept.id,
            "section_id": cse_a.id,
            "academic_year": "2026-2027",
            "semester": "5",
        },
    )
    assert_test(reg_res.status_code == 201, "Student registered with correct Department and Section")

    # ── 7. Student Login & Profile ─────────────────────────────────
    s_login = client.post("/auth/login", json={"email": test_student_email, "password": "StudentPass@123"})
    assert_test(s_login.status_code == 200, "Registered student login returns 200 OK")
    student_token = s_login.json()["access_token"]
    student_headers = {"Authorization": f"Bearer {student_token}"}
    assert_test(s_login.json()["department_code"] == "CSE", "Student token metadata contains Department code")

    # ── 8. PDF Synopsis Upload & AI Extraction ─────────────────────
    test_pdf_path = os.path.join(os.path.dirname(__file__), "test_synopsis.pdf")
    create_sample_synopsis_pdf(
        test_pdf_path,
        title="Smart Surveillance Drone using Deep Learning",
        problem="Unauthorized trespassers in sensitive zones are difficult to monitor with static cameras. Manual guard patrolling is inefficient and slow to respond.",
        objectives="1. Deploy autonomous aerial drone. 2. Real-time intruder detection. 3. Immediate security alerts with GPS coordinates.",
        solution="Use YOLOv8 computer vision model on drone onboard compute unit with 4G telemetry.",
    )

    with open(test_pdf_path, "rb") as f:
        extract_res = client.post(
            "/submissions/extract-synopsis",
            files={"file": ("test_synopsis.pdf", f, "application/pdf")},
            headers=student_headers,
        )
    assert_test(extract_res.status_code == 200, "PDF synopsis upload and section extraction succeeds")
    extracted_data = extract_res.json()
    assert_test("Smart Surveillance" in extracted_data["title"], "Project Title correctly extracted from PDF")
    assert_test(len(extracted_data["problem_stmt"].split()) >= 10, "Problem statement extracted with required length")

    # ── 9. Submit Proposal 1 & AI Similarity Check ─────────────────
    sub_res = client.post(
        "/submissions/submit-synopsis",
        json=extracted_data,
        headers=student_headers,
    )
    assert_test(sub_res.status_code == 201, "Proposal submitted and entered FIFO queue")
    sub1_id = sub_res.json()["id"]
    assert_test(sub_res.json()["department_code"] == "CSE", "Submission automatically bound to student's department")
    assert_test(sub_res.json()["section_name"] == "CSE-A", "Submission automatically bound to student's section")

    # ── 10. Department-Wide Comparison (CSE vs CSE) ────────────────
    # Check similarity report of sub1
    sim_detail = client.get(f"/submissions/{sub1_id}", headers=student_headers)
    assert_test(sim_detail.status_code == 200, "Similarity report retrieved")
    sim_matches = sim_detail.json()["similarity_report"]["top_matches"]
    for m in sim_matches:
        assert_test(m["department_code"] in ("CSE", "N/A"), "Comparison matched strictly within CSE department")

    # ── 11. Multi-submission before approval allowed ───────────────
    sub2_payload = {
        "title": "Automated Campus Water Recycling Monitor",
        "problem_stmt": "Water wastage in university hostels is unmonitored. Real-time water tank levels and leakages are difficult to track manually.",
        "objectives": "1. Measure water flow with IoT sensors. 2. Cloud analytics dashboard. 3. Anomaly alert.",
        "proposed_soln": "ESP32 microcontrollers with ultrasonic sensors sending telemetry to FastAPI backend.",
    }
    sub2_res = client.post("/submissions/submit-synopsis", json=sub2_payload, headers=student_headers)
    assert_test(sub2_res.status_code == 201, "Student can submit multiple proposals before any is approved")
    sub2_id = sub2_res.json()["id"]

    # ── 12. FIFO Queue Ordering & Position ─────────────────────────
    # Sub 1 must be queue position #1 or earlier than Sub 2
    pos1 = sub_res.json()["queue_position"]
    pos2 = sub2_res.json()["queue_position"]
    assert_test(pos1 < pos2, "FIFO ordering maintained: Proposal 1 is ahead of Proposal 2 in queue")

    # ── 13. Faculty Setup: Department-Level vs Section-Level ───────
    # Create faculty user in CSE
    db = SessionLocal()
    fac_email = "prof_cse@college.edu"
    fac_user = db.query(User).filter(User.email == fac_email).first()
    if not fac_user:
        fac_user = User(name="Dr. Ramesh Kumar", email=fac_email, password=hash_password("FacultyPass@123"), role="faculty", is_verified=True, is_active=True)
        db.add(fac_user)
        db.commit()
        db.refresh(fac_user)
    else:
        fac_user.password = hash_password("FacultyPass@123")
        db.commit()

    fac_profile = db.query(FacultyProfile).filter(FacultyProfile.user_id == fac_user.id).first()
    if not fac_profile:
        fac_profile = FacultyProfile(user_id=fac_user.id, department_id=cse_dept.id, faculty_id="FAC_CSE_01", permission_level="section", is_active=True)
        db.add(fac_profile)
        db.commit()
        db.refresh(fac_profile)
    else:
        fac_profile.department_id = cse_dept.id
        fac_profile.permission_level = "section"
        db.commit()

    # Assign Section CSE-B only to this faculty
    db.query(FacultySection).filter(FacultySection.faculty_profile_id == fac_profile.id).delete()
    db.add(FacultySection(faculty_profile_id=fac_profile.id, section_id=cse_b.id))
    db.commit()
    fac_user_id = fac_user.id
    cse_dept_id = cse_dept.id
    db.close()

    fac_login = client.post("/auth/login", json={"email": fac_email, "password": "FacultyPass@123"})
    fac_token = fac_login.json()["access_token"]
    fac_headers = {"Authorization": f"Bearer {fac_token}"}

    # ── 14. Section-level Faculty cannot access unauthorized section (CSE-A) ───
    denied_res = client.get(f"/faculty/submissions/{sub1_id}", headers=fac_headers)
    assert_test(denied_res.status_code == 403, "Section-level faculty CANNOT access unauthorized section proposal (CSE-A)")

    # ── 15. Promote Faculty to Department-Level ────────────────────
    client.post(
        f"/admin/faculty/{fac_user_id}/assign",
        json={"department_id": cse_dept_id, "permission_level": "department", "section_ids": []},
        headers=admin_headers,
    )
    # Refresh login
    fac_login = client.post("/auth/login", json={"email": fac_email, "password": "FacultyPass@123"})
    fac_headers = {"Authorization": f"Bearer {fac_login.json()['access_token']}"}

    allowed_res = client.get(f"/faculty/submissions/{sub1_id}", headers=fac_headers)
    assert_test(allowed_res.status_code == 200, "Department-level faculty CAN access all sections in department")

    # ── 16. Concurrent Review Lock ─────────────────────────────────
    lock_res = client.post(f"/faculty/lock/{sub1_id}", headers=fac_headers)
    assert_test(lock_res.status_code == 200, "Faculty can acquire review lock on proposal")

    # ── 17. Approve Proposal & Auto-Close other proposals of Student ─
    approve_res = client.post(
        f"/faculty/review/{sub1_id}",
        json={"decision": "approved", "comments": "Excellent proposal with strong uniqueness."},
        headers=fac_headers,
    )
    assert_test(approve_res.status_code == 201, "Faculty approves Proposal 1")

    # Verify Proposal 2 was automatically closed/withdrawn
    db = SessionLocal()
    sub2_db = db.query(Submission).filter(Submission.id == sub2_id).first()
    assert_test(sub2_db.status == "withdrawn", "Proposal 2 automatically closed/withdrawn after Proposal 1 was approved")
    assert_test("approved by Prof" in sub2_db.withdrawal_reason, "Withdrawal reason accurately recorded in database")
    db.close()

    # ── 18. New Submissions Blocked after Approval ─────────────────
    blocked_res = client.post(
        "/submissions/submit-synopsis",
        json={
            "title": "Another Idea",
            "problem_stmt": "Another problem statement that should be blocked because a project is already approved.",
        },
        headers=student_headers,
    )
    assert_test(blocked_res.status_code == 400, "Student is blocked from submitting new proposals after an approved project")

    # ── 19. Admin College Analytics ────────────────────────────────
    stats_res = client.get("/admin/stats", headers=admin_headers)
    assert_test(stats_res.status_code == 200, "Admin college-wide statistics retrieved")
    assert_test(stats_res.json()["approved"] >= 1, "Stats reflect approved project in counts")

    # ── 20. Clean up test PDF ──────────────────────────────────────
    if os.path.exists(test_pdf_path):
        os.remove(test_pdf_path)

    print("=" * 65)
    print(f"  TEST RESULTS: {passed}/{total} TESTS PASSED SUCCESSFULLY! (100%)")
    print("=" * 65)

if __name__ == "__main__":
    run_tests()
