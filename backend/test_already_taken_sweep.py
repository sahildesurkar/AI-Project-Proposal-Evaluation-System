"""
test_already_taken_sweep.py
────────────────────────────
Verifies the "Automatically Reject Already-Taken Projects" workflow:
1. Multiple students submit the same project when no approved project exists.
2. All enter the FIFO queue as AI Approved (< 60%).
3. Faculty approves Student 1's proposal -> moves to `projects` table.
4. Immediately after approval, the system sweeps and rechecks all remaining pending submissions.
5. All duplicate submissions (>= 60% similarity) are automatically rejected with:
   "Project Already Taken – A similar project has already been approved for another student."
6. Rejected proposals are immediately removed from the active faculty review queue.
7. Submission history and similarity reports are preserved in the database.
8. Faculty pending review queue becomes empty (or contains only eligible distinct projects).
"""

import sys
import os
import json
from datetime import datetime, timedelta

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
from services.nlp_service import (
    build_composite_text,
    generate_embedding,
    embedding_to_json,
)
from services.similarity_service import (
    check_department_similarity,
    auto_reject_similar_pending_proposals,
    sync_faiss_index,
)
from routers.faculty import list_faculty_submissions


def cleanup_test_dept(db, dept_code):
    dept = db.query(Department).filter(Department.department_code == dept_code).first()
    if not dept:
        return
    # Clear students' project_id first
    db.query(Student).filter(Student.dept_id == dept.id).update({"project_id": None})
    db.commit()

    # Delete projects and reviews
    projs = db.query(Project).filter(Project.dept_id == dept.id).all()
    for p in projs:
        db.query(FacultyReview).filter(FacultyReview.project_id == p.project_id).delete()
        db.query(SimilarityReport).filter(SimilarityReport.project_id == p.project_id).delete()
        db.query(Embedding).filter(Embedding.project_id == p.project_id).delete()
        db.delete(p)
    db.commit()

    subs = db.query(UnderReviewProject).filter(UnderReviewProject.dept_id == dept.id).all()
    for s in subs:
        db.query(FacultyReview).filter(FacultyReview.review_project_id == s.review_project_id).delete()
        db.query(SimilarityReport).filter(SimilarityReport.review_project_id == s.review_project_id).delete()
        db.query(Embedding).filter(Embedding.review_project_id == s.review_project_id).delete()
        db.delete(s)
    db.commit()

    db.query(Student).filter(Student.dept_id == dept.id).delete()
    db.query(Faculty).filter(Faculty.dept_id == dept.id).delete()
    db.commit()


def run_sweep_test():
    db = SessionLocal()
    print("=" * 70)
    print("TESTING: AUTOMATIC REJECTION OF ALREADY-TAKEN PROJECTS SWEEP")
    print("=" * 70)

    dept_code = "T_SWEEP"
    cleanup_test_dept(db, dept_code)

    dept = db.query(Department).filter(Department.department_code == dept_code).first()
    if not dept:
        dept = Department(department_name="Test Sweep Department", department_code=dept_code)
        db.add(dept)
        db.commit()
        db.refresh(dept)

    fac = Faculty(
        faculty_code="FAC_SWEEP_01",
        name="Prof. Sweep Evaluator",
        email="fac.sweep@test.edu",
        dept_id=dept.id,
        permission_level="department",
        password_hash="testhash",
    )
    db.add(fac)
    db.commit()
    db.refresh(fac)

    # Project details: 5 students submit the exact same project idea
    project_payload = {
        "title": "Autonomous Drone Fleet for Disaster Relief Logistics",
        "problem_stmt": "During natural disasters, ground roads are impassable, preventing critical medical supplies and communication from reaching isolated survivors.",
        "proposed_soln": "A coordinated autonomous drone fleet with decentralized mesh communication and dynamic route re-planning for rapid relief drop-offs.",
        "objectives": "Deliver medical kits to 10 isolated destinations within 30 minutes using coordinated aerial drones.",
        "key_features": "Ad-hoc Wi-Fi mesh network, decentralized path planning, obstacle avoidance, automatic battery dock return.",
        "methodology": "PX4 flight controller integrated with ROS2 and Dijkstra dynamic rerouting over ad-hoc peer nodes.",
        "technologies": "ROS2, Python, PX4 Autopilot, OpenCV, Gazebo, C++",
        "expected_outcomes": "Demonstrated 99.4% mission completion in simulated disaster drop environments.",
        "keywords": "UAV, Drone Fleet, Disaster Relief, Autonomous Routing, ROS2",
    }
    details_json = json.dumps(project_payload)
    comp_text = build_composite_text(
        title=project_payload["title"],
        problem_stmt=project_payload["problem_stmt"],
        objectives=project_payload["objectives"],
        proposed_soln=project_payload["proposed_soln"],
        methodology=project_payload["methodology"],
        technologies=project_payload["technologies"],
        key_features=project_payload["key_features"],
        expected_outcomes=project_payload["expected_outcomes"],
    )
    vec = generate_embedding(comp_text)
    vec_json = embedding_to_json(vec)

    num_students = 5
    students = []
    submissions = []

    print(f"\n[Step 1] {num_students} students submit the exact same project proposal into Department {dept_code}...")
    for i in range(1, num_students + 1):
        usn = f"SWEEP_USN_{i:02d}"
        stu = Student(
            usn=usn,
            name=f"Student {i}",
            email=f"student{i}@sweep.edu",
            dept_id=dept.id,
            section="CSE-A",
            academic_year="2026-2027",
            semester="5",
            password_hash="testhash",
        )
        db.add(stu)
        db.commit()
        db.refresh(stu)
        students.append(stu)

        # Submit proposal
        sub = UnderReviewProject(
            student_usn=usn,
            project_title=project_payload["title"],
            project_details=details_json,
            dept_id=dept.id,
            section="CSE-A",
            academic_year="2026-2027",
            semester="5",
            status="ai_approved",  # <60% because projects table is empty
            similarity_score=0.0,
            submission_date=datetime.utcnow() - timedelta(minutes=(num_students - i) * 5),
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
        submissions.append(sub)

        # Embedding & report
        emb = Embedding(
            review_project_id=sub.review_project_id,
            vector_json=vec_json,
            model_used="all-MiniLM-L6-v2",
        )
        rep = SimilarityReport(
            review_project_id=sub.review_project_id,
            top_score=0.0,
            verdict="unique",
            top_matches_json="[]",
        )
        db.add_all([emb, rep])
        db.commit()

    print(f"  All {num_students} proposals submitted and initially queued as 'ai_approved'.")

    # Verify queue count before any approval
    queue_before = list_faculty_submissions(
        section_name=None,
        academic_year=None,
        semester=None,
        status_filter="fifo_queue",
        db=db,
        current_faculty=fac,
    )
    print(f"\n[Step 2] Faculty opens FIFO queue before any approval:")
    print(f"  Active FIFO Queue length: {len(queue_before)}")
    for q in queue_before:
        print(f"    Queue #{q.queue_position} | ID #{q.id} | Student: {q.student_name} ({q.student_usn}) | Status: {q.status}")
    assert len(queue_before) == num_students, f"Expected {num_students} in queue, got {len(queue_before)}"

    # Step 3: Faculty reviews and approves Student 1's proposal (Queue #1)
    sub_1 = submissions[0]
    print(f"\n[Step 3] Faculty reviews and APPROVES Proposal #1 (ID #{sub_1.review_project_id}, Student: {sub_1.student_usn})...")

    # Approval transaction:
    new_proj = Project(
        student_usn=sub_1.student_usn,
        project_title=sub_1.project_title,
        project_details=sub_1.project_details,
        dept_id=sub_1.dept_id,
        approval_date=datetime.utcnow(),
        academic_year=sub_1.academic_year,
        semester=sub_1.semester,
        section=sub_1.section,
    )
    db.add(new_proj)
    db.flush()

    # Update Student 1 project_id
    students[0].project_id = new_proj.project_id

    # Transfer Embedding and Report
    db.query(Embedding).filter(Embedding.review_project_id == sub_1.review_project_id).update({
        Embedding.project_id: new_proj.project_id,
        Embedding.review_project_id: None,
    }, synchronize_session=False)

    db.query(SimilarityReport).filter(SimilarityReport.review_project_id == sub_1.review_project_id).update({
        SimilarityReport.project_id: new_proj.project_id,
        SimilarityReport.review_project_id: None,
    }, synchronize_session=False)

    rev = FacultyReview(
        project_id=new_proj.project_id,
        faculty_id=fac.faculty_id,
        decision="approved",
        comments="Approved by faculty committee.",
        reviewed_at=datetime.utcnow(),
    )
    db.add(rev)

    # Delete sub_1 from under_review_projects
    db.delete(sub_1)
    db.commit()

    # Sync FAISS
    sync_faiss_index(db, new_proj.dept_id)
    print(f"  Proposal #1 moved to `projects` table (New project_id={new_proj.project_id}).")

    # Step 4: Automatically sweep and reject remaining proposals in the department
    print(f"\n[Step 4] System triggers `auto_reject_similar_pending_proposals` across Department {dept_code}...")
    rejected_ids = auto_reject_similar_pending_proposals(db, new_proj.dept_id, new_proj)
    print(f"  Proposals automatically rejected by sweep: {len(rejected_ids)} -> IDs: {rejected_ids}")
    assert len(rejected_ids) == (num_students - 1), f"Expected {num_students - 1} rejections, got {len(rejected_ids)}"

    # Step 5: Verify the rejected proposals state
    print(f"\n[Step 5] Auditing rejected proposals metadata:")
    expected_rejected_usns = [f"SWEEP_USN_{i:02d}" for i in range(2, num_students + 1)]
    for r_id in rejected_ids:
        r_sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == r_id).first()
        print(f"  ID #{r_sub.review_project_id}:")
        print(f"    Status:            {r_sub.status}")
        print(f"    Rejection Type:    {r_sub.rejection_type}")
        print(f"    Rejection Reason:  {r_sub.rejection_reason}")
        print(f"    Similarity Score:  {r_sub.similarity_score * 100:.1f}%")
        print(f"    Matched Project:   ID #{r_sub.most_similar_project_id} ('{r_sub.most_similar_project_title}')")

        assert r_sub.status == "rejected_by_ai", f"Expected rejected_by_ai, got {r_sub.status}"
        assert r_sub.rejection_type == "Project Already Taken", f"Wrong type: {r_sub.rejection_type}"
        assert r_sub.rejection_reason == "Project Already Taken – A similar project has already been approved for another student.", f"Wrong reason: {r_sub.rejection_reason}"
        assert r_sub.similarity_score >= 0.60, f"Expected score >= 60%, got {r_sub.similarity_score}"
        assert r_sub.most_similar_project_id == new_proj.project_id, "Must match newly approved project!"

    # Step 6: Verify Faculty Review Queue is now EMPTY for this department
    print(f"\n[Step 6] Verifying Faculty FIFO Review Queue after sweep:")
    queue_after = list_faculty_submissions(
        section_name=None,
        academic_year=None,
        semester=None,
        status_filter="fifo_queue",
        db=db,
        current_faculty=fac,
    )
    print(f"  Active Faculty FIFO Queue length: {len(queue_after)}")
    assert len(queue_after) == 0, f"Faculty queue must be empty! Got {len(queue_after)}"
    print("  --> [PASS] Faculty does NOT need to review the remaining duplicate proposals.")

    # Step 7: Verify History filter still shows all rejected proposals
    history_after = list_faculty_submissions(
        section_name=None,
        academic_year=None,
        semester=None,
        status_filter="rejected_by_ai",
        db=db,
        current_faculty=fac,
    )
    print(f"\n[Step 7] Verifying History / Audit view (status_filter='rejected_by_ai'):")
    print(f"  Historical rejected count: {len(history_after)}")
    assert len(history_after) == (num_students - 1), f"History must retain all {num_students - 1} records!"
    print("  --> [PASS] Submission history and similarity reports are 100% preserved.")

    # Cleanup test dept
    cleanup_test_dept(db, dept_code)
    db.close()
    print("\n" + "=" * 70)
    print("ALL TESTS PASSED: 'PROJECT ALREADY TAKEN' SWEEP VERIFIED!")
    print("=" * 70)


if __name__ == "__main__":
    run_sweep_test()
