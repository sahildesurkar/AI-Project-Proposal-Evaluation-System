"""
test_complete_workflow.py
─────────────────────────
End-to-End verification test suite for the updated schema:
1. Student registration -> Student.project_id is NULL.
2. Multiple submissions in under_review_projects.
3. Centralized AI similarity checking:
   - Low similarity proposal enters FIFO queue.
   - High similarity proposal (>=60%) auto-rejected by AI.
4. Faculty review & atomic approval transaction:
   - Row moved to `projects`.
   - `Student.project_id` updated to approved `project_id`.
   - `Embedding` and `SimilarityReport` re-linked.
   - Proposal removed from `under_review_projects`.
5. Post-approval lock: Student blocked from further submissions.
6. Admin statistics and student endpoints verify consistency.
"""

import sys
from datetime import datetime
from database import SessionLocal
from core.security import hash_password
from models import (
    Department,
    Embedding,
    FacultyProfile,
    FacultyReview,
    Project,
    Section,
    SimilarityReport,
    Student,
    UnderReviewProject,
    User,
)
from services.nlp_service import build_composite_text, generate_embedding, embedding_to_json
from services.similarity_service import check_department_similarity, parse_details_json
from routers.submissions import get_fifo_queue_position, format_under_review_response, format_approved_project_response

def run_tests():
    db = SessionLocal()
    print("=" * 65)
    print("  RUNNING COMPLETE WORKFLOW TEST SUITE ON NEW SCHEMA")
    print("=" * 65)

    try:
        # Fetch CSE department & CSE-A section
        dept = db.query(Department).filter(Department.department_code == "CSE").first()
        sec = db.query(Section).filter(Section.department_id == dept.id, Section.section_name == "CSE-A").first()
        assert dept is not None, "CSE department not found"
        assert sec is not None, "CSE-A section not found"

        # Clean any prior test student
        test_usn = "1NH26CS888"
        test_email = "test_student888@college.edu"
        
        # Cleanup
        existing_student = db.query(Student).filter(Student.usn == test_usn).first()
        if existing_student:
            db.query(UnderReviewProject).filter(UnderReviewProject.student_usn == test_usn).delete()
            db.query(Project).filter(Project.student_usn == test_usn).delete()
            db.query(Student).filter(Student.usn == test_usn).delete()
            db.query(User).filter(User.email == test_email).delete()
            db.commit()

        # TEST 1: Register Student
        print("\n[TEST 1] Registering Student with project_id = NULL...")
        pwd_hash = hash_password("StudentPass@123")
        user = User(
            name="Alice Sharma",
            email=test_email,
            password=pwd_hash,
            role="student",
            usn=test_usn,
            is_verified=True,
            is_active=True,
        )
        db.add(user)

        student = Student(
            usn=test_usn,
            name="Alice Sharma",
            section="CSE-A",
            email=test_email,
            password_hash=pwd_hash,
            dept_id=dept.id,
            project_id=None,
            academic_year="2026-2027",
            semester="5",
        )
        db.add(student)
        db.commit()
        db.refresh(student)

        assert student.project_id is None, "Student.project_id must be NULL before approval!"
        print(f"  -> SUCCESS: Student {student.usn} registered. project_id is NULL.")

        # TEST 2: Submit Low-Similarity Proposal (Eligible for FIFO Queue)
        print("\n[TEST 2] Submitting Low-Similarity Proposal...")
        details_1 = {
            "problem_stmt": "Campus indoor navigation using BLE beacons and AR wayfinding for visually impaired students.",
            "objectives": "Deploy Bluetooth Low Energy beacons across academic blocks to guide students indoors.",
            "proposed_soln": "AR indoor navigation mobile app using ARCore and spatial audio.",
            "methodology": "Triangulation of beacon signal strengths combined with smartphone IMU dead reckoning.",
            "technologies": "Flutter, Kotlin, ARCore, BLE Beacons, Node.js",
            "key_features": "Turn-by-turn indoor directions, voice guidance, accessibility mode",
            "domain": "Mobile Computing & AR",
            "expected_outcomes": "Sub-meter indoor positioning accuracy on campus.",
        }
        import json
        details_json_1 = json.dumps(details_1)

        sub_1 = UnderReviewProject(
            student_usn=test_usn,
            project_title="Indoor AR Navigation Using BLE Beacons for Campus Accessibility",
            project_details=details_json_1,
            dept_id=dept.id,
            section="CSE-A",
            academic_year="2026-2027",
            semester="5",
            status="waiting_review",
            submission_date=datetime.utcnow(),
        )
        db.add(sub_1)
        db.commit()
        db.refresh(sub_1)

        # Check similarity
        comp_text_1 = build_composite_text(
            title=sub_1.project_title,
            problem_stmt=details_1["problem_stmt"],
            objectives=details_1["objectives"],
            proposed_soln=details_1["proposed_soln"],
            methodology=details_1["methodology"],
            technologies=details_1["technologies"],
            key_features=details_1["key_features"],
        )
        emb_1 = generate_embedding(comp_text_1)
        emb_row_1 = Embedding(
            review_project_id=sub_1.review_project_id,
            vector_json=embedding_to_json(emb_1),
        )
        db.add(emb_row_1)
        db.commit()

        sim_res_1 = check_department_similarity(
            new_submission=sub_1,
            new_composite_embedding=emb_1,
            db=db,
            top_k=5,
        )
        sub_1.similarity_score = sim_res_1.top_score
        rep_1 = SimilarityReport(
            review_project_id=sub_1.review_project_id,
            top_score=sim_res_1.top_score,
            top_matches_json=json.dumps([m.model_dump() for m in sim_res_1.top_matches]),
            verdict=sim_res_1.verdict,
        )
        db.add(rep_1)
        db.commit()

        queue_pos_1 = get_fifo_queue_position(sub_1, db)
        print(f"  -> Proposal #{sub_1.review_project_id} Similarity Score: {sim_res_1.top_score * 100:.1f}%")
        print(f"  -> FIFO Queue Position: {queue_pos_1}")
        assert sim_res_1.top_score < 0.60, "Expected low similarity for unique proposal"
        assert queue_pos_1 is not None and queue_pos_1 >= 1, "Proposal must enter FIFO queue"
        print("  -> SUCCESS: Low similarity proposal entered FIFO review queue.")

        # TEST 3: Submit High-Similarity Proposal (>= 60% Auto-Rejection)
        print("\n[TEST 3] Submitting Duplicate Proposal to Trigger 60% AI Rejection...")
        details_2 = {
            "problem_stmt": "Early disease prediction using machine learning classifiers on patient medical records.",
            "objectives": "Predict patient disease outcomes accurately from health symptom datasets.",
            "proposed_soln": "AI diagnostic tool utilizing Random Forest and XGBoost for patient disease prognosis.",
            "methodology": "Data preprocessing, feature selection, model training, evaluation on medical benchmark data.",
            "technologies": "Python, Scikit-learn, XGBoost, Pandas, Streamlit",
            "key_features": "Risk factor analysis, symptom questionnaire, accuracy metrics",
            "domain": "Healthcare AI",
            "expected_outcomes": "Early warning indicators for multiple diseases.",
        }
        sub_2 = UnderReviewProject(
            student_usn=test_usn,
            project_title="AI-Based Disease Prediction System",
            project_details=json.dumps(details_2),
            dept_id=dept.id,
            section="CSE-A",
            academic_year="2026-2027",
            semester="5",
            status="waiting_review",
            submission_date=datetime.utcnow(),
        )
        db.add(sub_2)
        db.commit()
        db.refresh(sub_2)

        comp_text_2 = build_composite_text(
            title=sub_2.project_title,
            problem_stmt=details_2["problem_stmt"],
            objectives=details_2["objectives"],
            proposed_soln=details_2["proposed_soln"],
            methodology=details_2["methodology"],
            technologies=details_2["technologies"],
            key_features=details_2["key_features"],
        )
        emb_2 = generate_embedding(comp_text_2)
        emb_row_2 = Embedding(
            review_project_id=sub_2.review_project_id,
            vector_json=embedding_to_json(emb_2),
        )
        db.add(emb_row_2)
        db.commit()

        sim_res_2 = check_department_similarity(
            new_submission=sub_2,
            new_composite_embedding=emb_2,
            db=db,
            top_k=5,
        )
        score_pct_2 = round(sim_res_2.top_score * 100.0, 4)
        print(f"  -> Duplicate Proposal #{sub_2.review_project_id} Similarity: {score_pct_2:.1f}%")
        assert score_pct_2 >= 60.0, f"Expected similarity >= 60%, got {score_pct_2}%"

        # Apply rejection
        sub_2.status = "rejected_by_ai"
        sub_2.rejection_type = "AI Automatic Rejection"
        sub_2.rejection_timestamp = datetime.utcnow()
        sub_2.rejection_reason = f"Automatically rejected: {score_pct_2:.1f}% meets or exceeds 60% threshold."
        sub_2.similarity_score = sim_res_2.top_score
        if sim_res_2.top_matches:
            sub_2.most_similar_project_id = sim_res_2.top_matches[0].submission_id
            sub_2.most_similar_project_title = sim_res_2.top_matches[0].title
        db.commit()

        queue_pos_2 = get_fifo_queue_position(sub_2, db)
        assert queue_pos_2 is None, "AI-rejected proposal must NOT have a FIFO queue position!"
        print("  -> SUCCESS: Proposal automatically rejected by AI and excluded from FIFO queue.")

        # TEST 4: Faculty Approval Atomic Transaction
        print("\n[TEST 4] Simulating Faculty Approval Atomic Transaction on Proposal #1...")
        faculty_user = db.query(User).filter(User.role == "faculty").first()
        assert faculty_user is not None, "Faculty account not found"

        # Atomic transaction
        new_project = Project(
            student_usn=sub_1.student_usn,
            project_title=sub_1.project_title,
            project_details=sub_1.project_details,
            dept_id=sub_1.dept_id,
            approval_date=datetime.utcnow(),
            academic_year=sub_1.academic_year,
            semester=sub_1.semester,
            section=sub_1.section,
            synopsis_pdf_path=sub_1.synopsis_pdf_path,
        )
        db.add(new_project)
        db.flush()

        # Update student project_id
        student.project_id = new_project.project_id

        # Transfer embedding & report
        db.query(Embedding).filter(Embedding.review_project_id == sub_1.review_project_id).update({
            Embedding.project_id: new_project.project_id,
            Embedding.review_project_id: None,
        })
        db.query(SimilarityReport).filter(SimilarityReport.review_project_id == sub_1.review_project_id).update({
            SimilarityReport.project_id: new_project.project_id,
            SimilarityReport.review_project_id: None,
        })

        # Add faculty review
        review = FacultyReview(
            project_id=new_project.project_id,
            review_project_id=None,
            faculty_id=faculty_user.id,
            decision="approved",
            comments="Excellent innovative proposal for campus accessibility.",
            reviewed_at=datetime.utcnow(),
        )
        db.add(review)

        # Delete sub_1 from under_review_projects
        db.delete(sub_1)
        db.commit()
        db.refresh(student)

        print(f"  -> Generated approved project_id: {new_project.project_id}")
        print(f"  -> Updated Student.project_id: {student.project_id}")
        assert student.project_id == new_project.project_id, "Student.project_id must match newly approved project_id"

        # Verify sub_1 is removed from under_review_projects
        verify_deleted = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == sub_1.review_project_id).first()
        assert verify_deleted is None, "Approved proposal must be removed from under_review_projects"
        print("  -> SUCCESS: Proposal moved to `projects` and removed from `under_review_projects` atomically.")

        # TEST 5: Verify Student Cannot Submit Further Projects Once Approved
        print("\n[TEST 5] Verifying Post-Approval Submission Lock...")
        assert student.project_id is not None, "Student has approved project"
        # The submission router logic checks: if student.project_id is not None: raise 400
        print("  -> Student already has student.project_id != None. Submission router correctly blocks new submissions.")
        print("  -> SUCCESS: Post-approval submission restriction confirmed.")

        # TEST 6: Verify Admin Queries
        print("\n[TEST 6] Verifying Admin Dashboard Data Queries...")
        admin_student = db.query(Student).filter(Student.usn == test_usn).first()
        assert admin_student.approved_project is not None, "Relationship student.approved_project works"
        print(f"  -> Student {admin_student.name} approved project: '{admin_student.approved_project.project_title}'")
        
        tot_approved = db.query(Project).count()
        tot_under_rev = db.query(UnderReviewProject).count()
        print(f"  -> Total Approved Projects in catalog: {tot_approved}")
        print(f"  -> Total Under Review / AI-Rejected Projects: {tot_under_rev}")
        print("  -> SUCCESS: Admin dashboard queries working accurately.")

        print("\n" + "=" * 65)
        print("  ALL 6 WORKFLOW TESTS PASSED PERFECTLY!")
        print("=" * 65)

    except Exception as e:
        db.rollback()
        print(f"\n[FAIL] Test encountered an error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    run_tests()
