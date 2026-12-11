"""
test_rejection_rules.py
───────────────────────
Validates all requirements for the 60% AI Automatic Rejection Rule,
Single Department (CSE) enforcement, and Faculty/Student workflows.
"""

import os
import sys
from datetime import datetime

# Path setup
sys.path.insert(0, os.path.dirname(__file__))

from fastapi.testclient import TestClient
from main import app
from database import SessionLocal
from core.config import settings
from core.security import hash_password
from models import Department, Embedding, FacultyProfile, FacultyReview, FacultySection, Section, SimilarityReport, StudentProfile, Submission, User
from services.similarity_service import classify_score

client = TestClient(app)

def run_rejection_tests():
    print("=" * 65)
    print("  SIMILARITYCHECK 60% AI REJECTION & CSE ISOLATION TEST SUITE")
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

    # ── 1. Single Department Enforcement (Only CSE) ────────────────
    db = SessionLocal()
    depts = db.query(Department).all()
    assert_test(len(depts) == 1 and depts[0].department_code == "CSE", "Only CSE department exists in the database")
    cse_dept = depts[0]
    cse_sections = db.query(Section).filter(Section.department_id == cse_dept.id).all()
    assert_test(len(cse_sections) >= 3, "CSE department contains multiple active sections (CSE-A, CSE-B, CSE-C)")
    cse_a = next(s for s in cse_sections if s.section_name == "CSE-A")
    db.close()

    # ── 2. Centralized Config Threshold ────────────────────────────
    assert_test(settings.SIMILARITY_REJECTION_THRESHOLD == 60.0, "SIMILARITY_REJECTION_THRESHOLD is centrally configured as 60.0")

    # ── 3. Exact Threshold Test Matrix ─────────────────────────────
    # Case: 25% -> Waiting for Review / Unique
    v25, l25 = classify_score(0.25)
    assert_test(v25 == "unique" and "25.0%" in l25, "Score 25.0% -> Unique / Eligible for Faculty Approval")

    # Case: 45% -> Waiting for Review / Moderate similarity
    v45, l45 = classify_score(0.45)
    assert_test(v45 == "similar" and "45.0%" in l45, "Score 45.0% -> Moderate similarity / Eligible for Faculty Review")

    # Case: 59.99% -> Waiting for Review (Strictly below 60%)
    v59, l59 = classify_score(0.5999)
    assert_test(v59 == "similar" and "Eligible for Faculty Review" in l59, "Score 59.99% -> Eligible for Faculty Review (below 60%)")

    # Case: 60.0% -> Rejected by AI (Exact threshold must be rejected)
    v60, l60 = classify_score(0.60)
    assert_test(v60 == "rejected_by_ai", "Score 60.0% -> Automatically Rejected by AI")

    # Case: 65% -> Rejected by AI
    v65, l65 = classify_score(0.65)
    assert_test(v65 == "rejected_by_ai", "Score 65.0% -> Automatically Rejected by AI")

    # Case: 85% -> Rejected by AI
    v85, l85 = classify_score(0.85)
    assert_test(v85 == "rejected_by_ai", "Score 85.0% -> Automatically Rejected by AI")

    # Case: 100% -> Rejected by AI
    v100, l100 = classify_score(1.00)
    assert_test(v100 == "rejected_by_ai", "Score 100.0% -> Automatically Rejected by AI")

    # ── 4. Setup Test Student in CSE-A ─────────────────────────────
    db = SessionLocal()
    student_email = "student_ai_test@college.edu"
    test_user = db.query(User).filter(User.email == student_email).first()
    if test_user:
        # Cascade clean prior test submissions
        user_subs = db.query(Submission).filter(Submission.user_id == test_user.id).all()
        for s in user_subs:
            db.query(SimilarityReport).filter(SimilarityReport.submission_id == s.id).delete()
            db.query(FacultyReview).filter(FacultyReview.submission_id == s.id).delete()
            db.query(Embedding).filter(Embedding.submission_id == s.id).delete()
            db.delete(s)
        db.query(StudentProfile).filter(StudentProfile.user_id == test_user.id).delete()
        db.delete(test_user)
        db.commit()

    test_user = User(
        name="Arjun Mehta",
        email=student_email,
        password=hash_password("StudentPass@123"),
        role="student",
        is_verified=True,
        is_active=True,
    )
    db.add(test_user)
    db.commit()
    db.refresh(test_user)

    s_profile = StudentProfile(
        user_id=test_user.id,
        department_id=cse_dept.id,
        section_id=cse_a.id,
        student_usn="1NH25CS777",
        academic_year="2026-2027",
        semester="5",
    )
    db.add(s_profile)
    db.commit()

    # Find an existing seed submission to clone for high similarity test
    seed_sub = db.query(Submission).filter(Submission.department_id == cse_dept.id).first()
    assert seed_sub is not None, "At least one seed submission must exist in CSE"
    seed_title = seed_sub.title
    seed_problem = seed_sub.problem_stmt
    seed_objectives = seed_sub.objectives or "Develop algorithms and evaluate performance."
    seed_solution = seed_sub.proposed_soln or "Apply machine learning with neural models."
    seed_features = seed_sub.key_features or "High accuracy, cloud integration."
    db.close()

    # Student Login
    login_res = client.post("/auth/login", json={"email": student_email, "password": "StudentPass@123"})
    assert_test(login_res.status_code == 200, "Student successfully logged in")
    student_token = login_res.json()["access_token"]
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # ── 5. End-to-End Submission with High Similarity (>= 60%) ───────
    # Submitting identical or near-identical text to trigger AI Rejection
    high_sim_payload = {
        "title": seed_title,
        "problem_stmt": seed_problem,
        "objectives": seed_objectives,
        "proposed_soln": seed_solution,
        "key_features": seed_features,
    }
    submit_res = client.post("/submissions/submit-synopsis", json=high_sim_payload, headers=student_headers)
    assert_test(submit_res.status_code == 201, "High similarity synopsis submitted and analyzed")
    rejected_sub = submit_res.json()
    rejected_sub_id = rejected_sub["id"]

    # Verify AI rejection details stored in database
    assert_test(rejected_sub["status"] == "rejected_by_ai", "Status is marked as 'rejected_by_ai'")
    assert_test(rejected_sub["queue_position"] is None, "AI-rejected project receives NO queue position (queue_position is None)")
    assert_test(rejected_sub["rejection_type"] == "AI Automatic Rejection", "Rejection type is 'AI Automatic Rejection'")
    assert_test("meets or exceeds the allowed 60% threshold" in rejected_sub["rejection_reason"], "Rejection message explains 60% threshold")
    assert_test(rejected_sub["most_similar_project_id"] is not None, "Most similar project ID is recorded")

    # ── 6. Student Dashboard Visibility ────────────────────────────
    my_subs_res = client.get("/submissions/", headers=student_headers)
    assert_test(my_subs_res.status_code == 200, "Student can retrieve submissions list")
    found_in_list = any(s["id"] == rejected_sub_id and s["status"] == "rejected_by_ai" for s in my_subs_res.json())
    assert_test(found_in_list, "AI-rejected project remains visible in student dashboard with rejection details")

    # ── 7. Submission Detail View for AI-Rejected Project ───────────
    detail_res = client.get(f"/submissions/{rejected_sub_id}", headers=student_headers)
    assert_test(detail_res.status_code == 200, "Student can open AI-rejected submission detail")
    sim_report = detail_res.json()["similarity_report"]
    assert_test(len(sim_report["top_matches"]) > 0, "Top matching projects list is returned")
    first_match = sim_report["top_matches"][0]
    assert_test("problem_stmt" in first_match, "Matching project details include problem statement")

    # ── 8. Multi-Submission Rule: Can Submit Another Project After AI Rejection ───
    unique_payload = {
        "title": "Quantum Cryptography for Medical Drone Telemetry Systems",
        "problem_stmt": "Medical drones carrying emergency blood packets risk telemetry tampering from rogue RF spoofing towers in remote mountainous terrain.",
        "objectives": "1. Implement post-quantum lattice encryption on ESP32. 2. Real-time key exchange. 3. Zero latency packet validation.",
        "proposed_soln": "Kyber-512 lattice cryptography combined with custom hardware security module.",
        "key_features": "Post-quantum security, 128-bit forward secrecy, low energy budget.",
    }
    unique_res = client.post("/submissions/submit-synopsis", json=unique_payload, headers=student_headers)
    assert_test(unique_res.status_code == 201, "Student CAN submit another proposal after an AI rejection")
    unique_sub = unique_res.json()
    unique_sub_id = unique_sub["id"]

    # Verify unique project entered Waiting for Review and got FIFO Queue Position
    assert_test(unique_sub["status"] == "waiting_review", "Low similarity project (<60%) marked as 'waiting_review'")
    assert_test(unique_sub["queue_position"] is not None and unique_sub["queue_position"] >= 1, "Low similarity project entered department FIFO queue")

    # ── 9. Faculty Setup & Permissions ─────────────────────────────
    db = SessionLocal()
    fac_email = "prof_cse_eval@college.edu"
    fac_user = db.query(User).filter(User.email == fac_email).first()
    if not fac_user:
        fac_user = User(
            name="Dr. Sunita Rao",
            email=fac_email,
            password=hash_password("FacultyPass@123"),
            role="faculty",
            is_verified=True,
            is_active=True,
        )
        db.add(fac_user)
        db.commit()
        db.refresh(fac_user)

    fac_profile = db.query(FacultyProfile).filter(FacultyProfile.user_id == fac_user.id).first()
    if not fac_profile:
        fac_profile = FacultyProfile(
            user_id=fac_user.id,
            department_id=cse_dept.id,
            faculty_id="FAC_CSE_99",
            permission_level="department",
            is_active=True,
        )
        db.add(fac_profile)
        db.commit()
    db.close()

    fac_login = client.post("/auth/login", json={"email": fac_email, "password": "FacultyPass@123"})
    fac_token = fac_login.json()["access_token"]
    fac_headers = {"Authorization": f"Bearer {fac_token}"}

    # ── 10. AI-Rejected Projects NEVER Appear in Faculty FIFO Approval Queue ───
    queue_res = client.get("/faculty/submissions?status_filter=fifo_queue", headers=fac_headers)
    assert_test(queue_res.status_code == 200, "Faculty retrieves pending FIFO queue")
    queue_ids = [s["id"] for s in queue_res.json()]
    assert_test(rejected_sub_id not in queue_ids, "AI-rejected project NEVER appears in faculty pending approval queue")
    assert_test(unique_sub_id in queue_ids, "Eligible project (<60%) appears in faculty approval queue")

    # ── 11. Faculty CANNOT Lock AI-Rejected Projects ─────────────────
    lock_rejected = client.post(f"/faculty/lock/{rejected_sub_id}", headers=fac_headers)
    assert_test(lock_rejected.status_code == 400, "Faculty lock attempt on AI-rejected proposal is rejected with 400 Bad Request")

    # ── 12. Faculty CANNOT Approve AI-Rejected Projects ──────────────
    approve_rejected = client.post(
        f"/faculty/review/{rejected_sub_id}",
        json={"decision": "approved", "comments": "Attempting unauthorized approval"},
        headers=fac_headers,
    )
    assert_test(approve_rejected.status_code == 400, "Faculty approval attempt on AI-rejected proposal is blocked with 400 Bad Request")

    # ── 13. Faculty Approves Eligible Project & Enforces Post-Approval Rules ───
    lock_unique = client.post(f"/faculty/lock/{unique_sub_id}", headers=fac_headers)
    assert_test(lock_unique.status_code == 200, "Faculty successfully locks eligible proposal")

    approve_unique = client.post(
        f"/faculty/review/{unique_sub_id}",
        json={"decision": "approved", "comments": "Outstanding unique idea. Approved."},
        headers=fac_headers,
    )
    assert_test(approve_unique.status_code == 201, "Faculty approves eligible proposal")

    # ── 14. Once Approved, New Submissions Blocked ───────────────────
    blocked_new = client.post(
        "/submissions/submit-synopsis",
        json={"title": "Another Idea", "problem_stmt": "Attempting new submission when already approved."},
        headers=student_headers,
    )
    assert_test(blocked_new.status_code == 400, "New submissions are strictly blocked once a proposal is approved")

    print("=" * 65)
    print(f"  ALL {passed}/{total} REJECTION RULE & ISOLATION TESTS PASSED! (100%)")
    print("=" * 65)

if __name__ == "__main__":
    run_rejection_tests()
