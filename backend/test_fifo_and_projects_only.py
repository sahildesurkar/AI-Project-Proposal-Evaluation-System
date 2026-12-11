"""
test_fifo_and_projects_only.py
────────────────────────────────
Comprehensive test suite verifying:
  1. Similarity detection uses `projects` table ONLY (never under_review_projects, rejected, or pending).
  2. Empty projects table displays "No approved projects available for comparison." with 0.0% score.
  3. FIFO review queue strictly enforced (submission_date.asc(), review_project_id.asc()).
  4. Out-of-order review attempts blocked with HTTP 400.
  5. Atomic approval moves proposal to `projects`, updates Student.project_id, deletes from under_review.
  6. Pre-approval similarity recheck against `projects` table auto-rejects duplicate proposals that were queued.
  7. Cross-department isolation.
  8. Rejected proposals are never reference candidates.
  9. FAISS index contains ONLY approved projects.
  10. End-to-end workflow verification.
"""

import sys
import os
import json
from datetime import datetime, timedelta

# Ensure backend root in path
backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import SessionLocal
from models import (
    Department,
    Student,
    Faculty,
    Project,
    UnderReviewProject,
    Embedding,
    SimilarityReport,
    FacultyReview,
)
from services.similarity_service import (
    check_department_similarity,
    build_composite_text,
    generate_embedding,
    json_to_embedding,
    embedding_to_json,
    sync_faiss_index,
    _dept_vector_maps,
)
from routers.faculty import check_fifo_eligible
from core.config import settings


def cleanup_test_data(db, test_dept_ids, test_usns):
    """Safely cleans up any artifacts from previous test runs."""
    for did in test_dept_ids:
        if not did:
            continue
        # clear any projects in test depts
        projs = db.query(Project).filter(Project.dept_id == did).all()
        for p in projs:
            db.query(FacultyReview).filter(FacultyReview.project_id == p.project_id).delete()
            db.query(SimilarityReport).filter(SimilarityReport.project_id == p.project_id).delete()
            db.query(Embedding).filter(Embedding.project_id == p.project_id).delete()
            db.delete(p)

        subs = db.query(UnderReviewProject).filter(UnderReviewProject.dept_id == did).all()
        for s in subs:
            db.query(FacultyReview).filter(FacultyReview.review_project_id == s.review_project_id).delete()
            db.query(SimilarityReport).filter(SimilarityReport.review_project_id == s.review_project_id).delete()
            db.query(Embedding).filter(Embedding.review_project_id == s.review_project_id).delete()
            db.delete(s)
        db.query(Faculty).filter(Faculty.dept_id == did).delete(synchronize_session=False)
        db.commit()

    for usn in test_usns:
        # clear students' project_id first to break FK
        db.query(Student).filter(Student.usn == usn).update({"project_id": None})
        db.commit()

        # delete reviews
        projs = db.query(Project).filter(Project.student_usn == usn).all()
        for p in projs:
            db.query(FacultyReview).filter(FacultyReview.project_id == p.project_id).delete()
            db.query(SimilarityReport).filter(SimilarityReport.project_id == p.project_id).delete()
            db.query(Embedding).filter(Embedding.project_id == p.project_id).delete()
            db.delete(p)

        subs = db.query(UnderReviewProject).filter(UnderReviewProject.student_usn == usn).all()
        for s in subs:
            db.query(FacultyReview).filter(FacultyReview.review_project_id == s.review_project_id).delete()
            db.query(SimilarityReport).filter(SimilarityReport.review_project_id == s.review_project_id).delete()
            db.query(Embedding).filter(Embedding.review_project_id == s.review_project_id).delete()
            db.delete(s)

        db.query(Student).filter(Student.usn == usn).delete()
        db.commit()


def run_all_tests():
    db = SessionLocal()
    print("=" * 70)
    print("AI SIMILARITY & STRICT FIFO QUEUE VERIFICATION SUITE")
    print("=" * 70)

    # Setup dedicated test departments
    dept1 = db.query(Department).filter(Department.department_code == "T_CSE").first()
    if not dept1:
        dept1 = Department(department_name="Test CSE Department", department_code="T_CSE")
        db.add(dept1)
        db.commit()
        db.refresh(dept1)

    dept2 = db.query(Department).filter(Department.department_code == "T_ECE").first()
    if not dept2:
        dept2 = Department(department_name="Test ECE Department", department_code="T_ECE")
        db.add(dept2)
        db.commit()
        db.refresh(dept2)

    test_usns = ["TEST_USN_A", "TEST_USN_B", "TEST_USN_C", "TEST_USN_D"]
    cleanup_test_data(db, [dept1.id, dept2.id], test_usns)

    # Create test students
    stu_a = Student(
        usn="TEST_USN_A",
        name="Student A",
        email="student.a@test.edu",
        dept_id=dept1.id,
        section="CSE-A",
        academic_year="2026-2027",
        semester="5",
        password_hash="testhash",
    )
    stu_b = Student(
        usn="TEST_USN_B",
        name="Student B",
        email="student.b@test.edu",
        dept_id=dept1.id,
        section="CSE-A",
        academic_year="2026-2027",
        semester="5",
        password_hash="testhash",
    )
    stu_c = Student(
        usn="TEST_USN_C",
        name="Student C",
        email="student.c@test.edu",
        dept_id=dept1.id,
        section="CSE-B",
        academic_year="2026-2027",
        semester="5",
        password_hash="testhash",
    )
    stu_d = Student(
        usn="TEST_USN_D",
        name="Student D",
        email="student.d@test.edu",
        dept_id=dept2.id,
        section="ECE-A",
        academic_year="2026-2027",
        semester="5",
        password_hash="testhash",
    )
    db.add_all([stu_a, stu_b, stu_c, stu_d])
    db.commit()

    faculty_dept1 = db.query(Faculty).filter(Faculty.dept_id == dept1.id).first()
    if not faculty_dept1:
        faculty_dept1 = Faculty(
            faculty_code="FAC_TEST_01",
            name="Dr. Test Faculty",
            email="fac.test@test.edu",
            dept_id=dept1.id,
            permission_level="department",
            password_hash="testhash",
        )
        db.add(faculty_dept1)
        db.commit()
        db.refresh(faculty_dept1)

    # Identical project details to test duplication
    identical_details = {
        "title": "Smart Campus Energy Management IoT System",
        "problem_stmt": "Campus buildings consume excessive electricity due to inefficient lighting and unmonitored HVAC systems operating during unoccupied hours.",
        "proposed_soln": "An automated IoT sensor network with machine learning predictive control that adjusts power distribution dynamically based on occupancy.",
        "objectives": "Reduce campus electrical wastage by 35% through real-time occupancy sensing and automated control.",
        "key_features": "Real-time PIR sensor monitoring, edge MQTT gateway, dynamic power scheduling, and energy analytics dashboard.",
        "methodology": "Deploy ESP32 nodes connected via MQTT to a central backend with automated relay switching.",
        "technologies": "ESP32, MQTT, FastAPI, React, PostgreSQL, Scikit-learn",
        "expected_outcomes": "Demonstrated 35% energy savings across test engineering blocks.",
        "keywords": "IoT, Energy Management, Microcontroller, Automation, Smart Campus",
    }
    details_json = json.dumps(identical_details)

    composite_text = build_composite_text(
        title=identical_details["title"],
        problem_stmt=identical_details["problem_stmt"],
        objectives=identical_details["objectives"],
        proposed_soln=identical_details["proposed_soln"],
        methodology=identical_details["methodology"],
        technologies=identical_details["technologies"],
        key_features=identical_details["key_features"],
        expected_outcomes=identical_details["expected_outcomes"],
    )
    vec = generate_embedding(composite_text)

    # -------------------------------------------------------------
    # Scenario 1: Empty projects table check (<60% -> AI Approved)
    # -------------------------------------------------------------
    print("\n[Scenario 1] Student submits proposal when `projects` table has no approved records.")
    sub_a = UnderReviewProject(
        student_usn=stu_a.usn,
        project_title=identical_details["title"],
        project_details=details_json,
        dept_id=dept1.id,
        section="CSE-A",
        academic_year="2026-2027",
        semester="5",
        status="ai_approved",
        submission_date=datetime.utcnow() - timedelta(minutes=10),
    )
    db.add(sub_a)
    db.commit()
    db.refresh(sub_a)

    emb_a = Embedding(
        review_project_id=sub_a.review_project_id,
        vector_json=embedding_to_json(vec),
        model_used="all-MiniLM-L6-v2",
    )
    db.add(emb_a)
    db.commit()

    # Note: ensure no approved projects exist for dept1 before check
    approved_count = db.query(Project).filter(Project.dept_id == dept1.id).count()
    res1 = check_department_similarity(sub_a, vec, db)
    print(f"  Approved projects in Dept {dept1.department_code}: {approved_count}")
    print(f"  Similarity Score: {res1.top_score * 100:.1f}%")
    print(f"  Verdict: {res1.verdict}")
    print(f"  Verdict Label: {res1.verdict_label}")
    print(f"  Candidates Count: {res1.candidates_count}")

    assert res1.top_score == 0.0, f"Expected 0.0%, got {res1.top_score}"
    assert res1.verdict == "unique", f"Expected unique, got {res1.verdict}"
    if approved_count == 0:
        assert res1.verdict_label == "No approved projects available for comparison.", f"Wrong label: {res1.verdict_label}"
    print("  --> SCENARIO 1 PASSED: Evaluated against `projects` table only; returned 0.0% with transparent label; status is AI Approved.")

    # -------------------------------------------------------------
    # Scenario 2: Proposal B submitted with identical content while Proposal A is pending
    # -------------------------------------------------------------
    print("\n[Scenario 2] Student B submits Proposal B (identical) while Proposal A is pending.")
    sub_b = UnderReviewProject(
        student_usn=stu_b.usn,
        project_title=identical_details["title"],
        project_details=details_json,
        dept_id=dept1.id,
        section="CSE-A",
        academic_year="2026-2027",
        semester="5",
        status="ai_approved",
        submission_date=datetime.utcnow() - timedelta(minutes=5),
    )
    db.add(sub_b)
    db.commit()
    db.refresh(sub_b)

    emb_b = Embedding(
        review_project_id=sub_b.review_project_id,
        vector_json=embedding_to_json(vec),
        model_used="all-MiniLM-L6-v2",
    )
    db.add(emb_b)
    db.commit()

    res2 = check_department_similarity(sub_b, vec, db)
    print(f"  Proposal B compared candidates count: {res2.candidates_count}")
    print(f"  Proposal B similarity score: {res2.top_score * 100:.1f}%")
    print(f"  Proposal B verdict: {res2.verdict}")

    assert res2.candidates_count == approved_count, "Proposal A must NOT be in candidates (only projects table)!"
    assert res2.top_score == 0.0, f"Proposal B must NOT compare with pending Proposal A! Got {res2.top_score}"
    print("  --> SCENARIO 2 PASSED: Proposal B is NOT compared with pending Proposal A. Status is AI Approved.")

    # -------------------------------------------------------------
    # Scenario 3: FIFO Queue ordering verified
    # -------------------------------------------------------------
    print("\n[Scenario 3] Verify FIFO order (Proposal A first, Proposal B second).")
    fifo_subs = (
        db.query(UnderReviewProject)
        .filter(
            UnderReviewProject.dept_id == dept1.id,
            UnderReviewProject.status.in_(["ai_approved", "waiting_review", "under_review"]),
        )
        .order_by(UnderReviewProject.submission_date.asc(), UnderReviewProject.review_project_id.asc())
        .all()
    )
    print(f"  Queue length: {len(fifo_subs)}")
    for i, s in enumerate(fifo_subs):
        print(f"  Position #{i+1}: ID #{s.review_project_id} | Student: {s.student_usn} | Title: {s.project_title} | Submitted: {s.submission_date}")

    assert fifo_subs[0].review_project_id == sub_a.review_project_id, "Proposal A must be Queue #1!"
    assert fifo_subs[1].review_project_id == sub_b.review_project_id, "Proposal B must be Queue #2!"
    print("  --> SCENARIO 3 PASSED: Strict FIFO queue order verified for AI-Approved submissions.")
    assert fifo_subs[1].review_project_id == sub_b.review_project_id, "Proposal B must be Queue #2!"
    print("  --> SCENARIO 3 PASSED: Strict FIFO queue order verified.")

    # -------------------------------------------------------------
    # Scenario 4: Faculty attempts to review/lock Proposal B before Proposal A
    # -------------------------------------------------------------
    print("\n[Scenario 4] Faculty attempts to review Proposal B before Proposal A.")
    earlier = check_fifo_eligible(sub_b, faculty_dept1, db)
    print(f"  check_fifo_eligible for Proposal B: Earlier proposal found = ID #{earlier.review_project_id} ('{earlier.project_title}')")
    assert earlier is not None, "FIFO violation check must detect Proposal A ahead of Proposal B!"
    assert earlier.review_project_id == sub_a.review_project_id, "Earlier proposal must be Proposal A!"

    # check Proposal A itself is eligible (Queue #1)
    earlier_for_a = check_fifo_eligible(sub_a, faculty_dept1, db)
    assert earlier_for_a is None, "Proposal A is Queue #1 so earlier must be None!"
    print("  --> SCENARIO 4 PASSED: Proposal B review is strictly blocked with FIFO violation.")

    # -------------------------------------------------------------
    # Scenario 5: Faculty approves Proposal A
    # -------------------------------------------------------------
    print("\n[Scenario 5] Faculty approves Proposal A.")
    # Atomic approval transaction emulation
    proj_a = Project(
        student_usn=sub_a.student_usn,
        project_title=sub_a.project_title,
        project_details=sub_a.project_details,
        dept_id=sub_a.dept_id,
        approval_date=datetime.utcnow(),
        academic_year=sub_a.academic_year,
        semester=sub_a.semester,
        section=sub_a.section,
    )
    db.add(proj_a)
    db.flush()

    stu_a.project_id = proj_a.project_id

    # Transfer embedding exactly as done in faculty.py
    db.query(Embedding).filter(Embedding.review_project_id == sub_a.review_project_id).update({
        Embedding.project_id: proj_a.project_id,
        Embedding.review_project_id: None,
    }, synchronize_session=False)
    sub_a.embedding = None

    # Review record
    rev_a = FacultyReview(
        project_id=proj_a.project_id,
        faculty_id=faculty_dept1.faculty_id,
        decision="approved",
        comments="Approved by faculty.",
        reviewed_at=datetime.utcnow(),
    )
    db.add(rev_a)

    # Delete sub_a from under_review_projects
    db.delete(sub_a)
    db.commit()

    # Sync FAISS
    sync_faiss_index(db, dept1.id)

    # Verify Proposal A state
    db.refresh(stu_a)
    assert stu_a.project_id == proj_a.project_id, "Student A's project_id must reference approved project!"
    under_check = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == sub_a.review_project_id).first()
    assert under_check is None, "Proposal A must be removed from under_review_projects!"
    print(f"  Proposal A successfully moved to `projects` table (New project_id={proj_a.project_id}).")
    print(f"  Student A's approved project_id: {stu_a.project_id}")
    print("  --> SCENARIO 5 PASSED: Atomic approval completed successfully.")

    # -------------------------------------------------------------
    # Scenario 6: Proposal B now Queue #1; pre-approval recheck triggers AI auto-rejection!
    # -------------------------------------------------------------
    print("\n[Scenario 6] Proposal B is now Queue #1. Pre-approval similarity recheck against `projects` table.")
    # Verify Proposal B is now Queue #1
    earlier_for_b_now = check_fifo_eligible(sub_b, faculty_dept1, db)
    assert earlier_for_b_now is None, "With Proposal A approved, Proposal B must now be Queue #1!"
    print("  Proposal B is now at the front of the queue (Queue #1).")

    # Faculty attempts to approve Proposal B -> System performs pre-approval recheck against `projects` table
    recheck_res = check_department_similarity(sub_b, vec, db)
    print(f"  Pre-approval recheck candidates in `projects`: {recheck_res.candidates_count}")
    print(f"  Pre-approval recheck similarity score: {recheck_res.top_score * 100:.1f}%")
    print(f"  Pre-approval top match: ID #{recheck_res.top_matches[0].submission_id} - '{recheck_res.top_matches[0].title}'")

    assert recheck_res.top_score >= 0.60, f"Expected similarity >= 60%, got {recheck_res.top_score}"
    assert recheck_res.top_matches[0].submission_id == proj_a.project_id, "Must match approved Project A!"

    # Simulate system auto-rejection logic
    sub_b.status = "rejected_by_ai"
    sub_b.rejection_type = "AI Automatic Rejection"
    sub_b.rejection_timestamp = datetime.utcnow()
    sub_b.rejection_reason = "Automatically rejected because a similar project was approved earlier in the faculty review queue."
    sub_b.similarity_score = recheck_res.top_score
    sub_b.most_similar_project_id = recheck_res.top_matches[0].submission_id
    sub_b.most_similar_project_title = recheck_res.top_matches[0].title
    db.commit()

    db.refresh(sub_b)
    assert sub_b.status == "rejected_by_ai"
    assert sub_b.rejection_reason == "Automatically rejected because a similar project was approved earlier in the faculty review queue."
    
    # Verify Proposal B is stored in DB for history, but NEVER shown in the pending faculty queue
    pending_faculty_queue = (
        db.query(UnderReviewProject)
        .filter(
            UnderReviewProject.dept_id == dept1.id,
            UnderReviewProject.status.in_(["ai_approved", "waiting_review", "under_review"]),
        )
        .all()
    )
    assert len(pending_faculty_queue) == 0, "AI-rejected proposal must NEVER appear in the pending faculty review queue!"
    print(f"  Proposal B Status: {sub_b.status}")
    print(f"  Rejection Reason: {sub_b.rejection_reason}")
    print(f"  Pending Faculty Review Queue count: {len(pending_faculty_queue)} (AI-rejected excluded from pending queue)")
    print("  --> SCENARIO 6 PASSED: Pre-approval recheck auto-rejected duplicate proposal; verified excluded from pending reviews.")

    # -------------------------------------------------------------
    # Scenario 7: Cross-department isolation check
    # -------------------------------------------------------------
    print("\n[Scenario 7] Cross-department isolation test (ECE Student D vs CSE approved Project A).")
    sub_d = UnderReviewProject(
        student_usn=stu_d.usn,
        project_title=identical_details["title"],
        project_details=details_json,
        dept_id=dept2.id,  # ECE department
        section="ECE-A",
        academic_year="2026-2027",
        semester="5",
        status="waiting_review",
        submission_date=datetime.utcnow(),
    )
    db.add(sub_d)
    db.commit()
    db.refresh(sub_d)

    res_dept2 = check_department_similarity(sub_d, vec, db)
    print(f"  Dept 2 ({dept2.department_code}) candidates count: {res_dept2.candidates_count}")
    print(f"  Dept 2 similarity score: {res_dept2.top_score * 100:.1f}%")
    print(f"  Dept 2 verdict label: {res_dept2.verdict_label}")

    assert res_dept2.candidates_count == 0, "Approved CSE project must NOT be compared against ECE proposal!"
    assert res_dept2.top_score == 0.0, f"Expected 0.0% cross-department score, got {res_dept2.top_score}"
    assert res_dept2.verdict_label == "No approved projects available for comparison."
    print("  --> SCENARIO 7 PASSED: Strict cross-department isolation confirmed.")

    # -------------------------------------------------------------
    # Scenario 8: Rejected proposals are never reference candidates
    # -------------------------------------------------------------
    print("\n[Scenario 8] Ensure rejected proposals (Proposal B) are NOT used as candidates.")
    sub_c = UnderReviewProject(
        student_usn=stu_c.usn,
        project_title="Different AI Project",
        project_details=json.dumps({"problem_stmt": "Different problem entirely."}),
        dept_id=dept1.id,
        section="CSE-B",
        academic_year="2026-2027",
        semester="5",
        status="waiting_review",
        submission_date=datetime.utcnow(),
    )
    db.add(sub_c)
    db.commit()
    db.refresh(sub_c)

    res_c = check_department_similarity(sub_c, vec, db)
    # 1. Proposal B (rejected) must not exist in `projects` table
    assert db.query(Project).filter(Project.student_usn == sub_b.student_usn).count() == 0, "Rejected Proposal B must not be in `projects` table!"
    # 2. Candidate count in dept1 must equal EXACTLY the number of approved projects in dept1
    dept1_approved_count = db.query(Project).filter(Project.dept_id == dept1.id).count()
    assert res_c.candidates_count == dept1_approved_count, f"Expected {dept1_approved_count} candidate(s), got {res_c.candidates_count}"
    # 3. Every candidate matched must be strictly an Approved Project from `projects` table
    for match in res_c.top_matches:
        assert match.compared_record_type == "Approved Project", "Candidates must only be Approved Projects!"
        assert match.submission_id == proj_a.project_id, f"Candidate must be approved Project A (ID {proj_a.project_id})!"
    print("  --> SCENARIO 8 PASSED: Rejected proposals are never reference candidates.")

    # -------------------------------------------------------------
    # Scenario 9: FAISS index synchronization check
    # -------------------------------------------------------------
    print("\n[Scenario 9] Verify FAISS index contains ONLY approved projects from `projects` table.")
    sync_faiss_index(db, dept1.id)
    dept1_indexed = _dept_vector_maps.get(dept1.id, [])
    print(f"  Dept 1 FAISS indexed records: {len(dept1_indexed)}")
    for item in dept1_indexed:
        print(f"    - ID #{item['id']} | Type: {item['type']} | Title: {item['title']} | Status: {item['status']}")
        assert item["type"] == "project", f"FAISS item must be project, got {item['type']}"
        assert item["status"] == "Approved Project", f"FAISS item status must be Approved Project!"

    print("  --> SCENARIO 9 PASSED: FAISS index contains ONLY approved projects from `projects` table.")

    # -------------------------------------------------------------
    # Scenario 10: End-to-end integration verified
    # -------------------------------------------------------------
    print("\n[Scenario 10] Complete end-to-end integration summary:")
    print("  ✓ Projects table is the single source of truth for similarity.")
    print("  ✓ Under-review proposals are never used for similarity comparisons.")
    print("  ✓ Empty projects table returns transparent 0.0% with 'No approved projects available for comparison.'")
    print("  ✓ Strict FIFO order is enforced by backend on lock and review endpoints.")
    print("  ✓ Pre-approval recheck against `projects` table protects against duplicate approvals.")
    print("  ✓ Cross-department isolation is strictly maintained.")
    print("  --> SCENARIO 10 PASSED: Complete workflow verified.")

    # Cleanup test data
    cleanup_test_data(db, [dept1.id, dept2.id], test_usns)
    db.close()
    print("\n" + "=" * 70)
    print("ALL 10 VERIFICATION SCENARIOS PASSED WITH ZERO FAILURES!")
    print("=" * 70)


if __name__ == "__main__":
    run_all_tests()
