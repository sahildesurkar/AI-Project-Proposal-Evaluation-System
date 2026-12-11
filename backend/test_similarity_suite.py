"""
backend/test_similarity_suite.py
─────────────────────────────────
Comprehensive Test Suite for the Fixed AI Similarity Detection Module.
Validates the 8 mandatory test cases required by the user prompt:
  1. Two identical project proposals -> Very high similarity (>= 90%)
  2. Same project with different wording -> High similarity (>= 60%)
  3. Same domain but different objectives -> Lower similarity (<= 45%)
  4. Completely unrelated projects -> Low similarity (<= 30%)
  5. Same technologies but different functionality -> Low or moderate similarity (<= 35%)
  6. Empty or incomplete proposal -> Insufficient data warning (not auto-rejected)
  7. Project compared with itself -> Excluded
  8. Project from another department -> Excluded
"""

import sys
import os
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal
from models import Department, Section, Student, Project, UnderReviewProject, Embedding, SimilarityReport
from services.nlp_service import build_composite_text, generate_embedding, embedding_to_json
from services.similarity_service import check_department_similarity, parse_details_json

def run_tests():
    print("=" * 75)
    print("RUNNING MANDATORY AI SIMILARITY MODULE VERIFICATION SUITE")
    print("=" * 75)

    db = SessionLocal()
    passed = 0
    total = 0

    def assert_case(name, condition, details=""):
        nonlocal passed, total
        total += 1
        status = "PASSED" if condition else "FAILED"
        print(f"[{status}] Test #{total}: {name}")
        if details:
            print(f"       -> {details}")
        if condition:
            passed += 1
        else:
            print("       -> ERROR: Test condition failed!")

    dept_cse = db.query(Department).filter(Department.department_code == "CSE").first()
    assert dept_cse is not None, "CSE department must exist"

    # Ensure a second department exists for cross-department isolation test
    dept_ece = db.query(Department).filter(Department.department_code == "ECE").first()
    if not dept_ece:
        dept_ece = Department(
            department_name="Electronics & Communication Engineering",
            department_code="ECE",
            description="ECE Department"
        )
        db.add(dept_ece)
        db.commit()
        db.refresh(dept_ece)

    # Ensure test student records exist in students table
    def ensure_test_student(usn, name, dept_id, section_name="CSE-A"):
        st = db.query(Student).filter(Student.usn == usn).first()
        if not st:
            st = Student(
                name=name,
                email=f"{usn.lower()}@college.edu",
                password_hash="testpasshash",
                usn=usn,
                dept_id=dept_id,
                section=section_name,
                academic_year="2026-2027",
                semester="5"
            )
            db.add(st)
            db.commit()
            db.refresh(st)
        return st

    ensure_test_student("1CS26REF01", "Ref Student 1", dept_cse.id, "CSE-A")
    ensure_test_student("1CS26STUD01", "Test Student 1", dept_cse.id, "CSE-A")
    ensure_test_student("1CS26STUD02", "Test Student 2", dept_cse.id, "CSE-B")
    ensure_test_student("1CS26STUD03", "Test Student 3", dept_cse.id, "CSE-C")
    ensure_test_student("1CS26STUD04", "Test Student 4", dept_cse.id, "CSE-A")
    ensure_test_student("1CS26STUD05", "Test Student 5", dept_cse.id, "CSE-B")
    ensure_test_student("1CS26STUD06", "Test Student 6", dept_cse.id, "CSE-C")
    ensure_test_student("1EC26REF01", "ECE Ref Student", dept_ece.id, "ECE-A")
    ensure_test_student("1EC26STUD01", "ECE Test Student", dept_ece.id, "ECE-A")

    # ─────────────────────────────────────────────────────────────
    # TEST CASE 1: Two identical project proposals -> Very high similarity (>= 90%)
    # ─────────────────────────────────────────────────────────────
    print("\n--- TEST CASE 1: Two Identical Proposals ---")
    identical_details = {
        "title": "Autonomous Drone Navigation via Deep Reinforcement Learning",
        "problem_stmt": "GPS-denied indoor environments cause traditional autonomous drones to collide with dynamic obstacles and lose navigational integrity.",
        "proposed_soln": "Implement a Proximal Policy Optimization (PPO) reinforcement learning agent using stereo visual odometry for real-time obstacle avoidance.",
        "objectives": "1. Build indoor visual odometry pipeline.\n2. Train PPO agent in AirSim simulator.\n3. Achieve sub-meter drift over 100m flight paths.",
        "key_features": "Real-time depth estimation, stereo camera perception, obstacle avoidance policy, fail-safe emergency landing.",
        "methodology": "Sim-to-real transfer with domain randomization trained on synthetic indoor meshes using PyTorch and ROS.",
        "technologies": "Python, PyTorch, AirSim, ROS, OpenCV, CUDA",
        "expected_outcomes": "Demonstrated 98% collision-free indoor navigation rate at velocities up to 3 m/s.",
    }

    # Reference project in DB
    ref_proj1 = Project(
        student_usn="1CS26REF01",
        project_title=identical_details["title"],
        project_details=json.dumps(identical_details),
        dept_id=dept_cse.id,
        section="CSE-A",
        academic_year="2026-2027",
        approval_date=datetime.utcnow()
    )
    db.add(ref_proj1)
    db.flush()
    emb1 = Embedding(
        project_id=ref_proj1.project_id,
        vector_json=embedding_to_json(generate_embedding(build_composite_text(**identical_details)))
    )
    db.add(emb1)
    db.commit()

    # Submission identical to ref_proj1
    sub1 = UnderReviewProject(
        student_usn="1CS26STUD01",
        dept_id=dept_cse.id,
        section="CSE-A",
        project_title=identical_details["title"],
        project_details=json.dumps(identical_details),
        status="waiting_review",
        submission_date=datetime.utcnow()
    )
    db.add(sub1)
    db.flush()
    comp_emb1 = generate_embedding(build_composite_text(**identical_details))
    res1 = check_department_similarity(sub1, comp_emb1, db)

    assert_case(
        "Two identical project proposals generate very high similarity (>= 90%)",
        res1.top_score >= 0.90,
        f"Score: {res1.top_score_percent}, Expected >= 90%, Verdict: {res1.verdict}"
    )

    # ─────────────────────────────────────────────────────────────
    # TEST CASE 2: Same project with different wording -> High similarity (>= 60%)
    # ─────────────────────────────────────────────────────────────
    print("\n--- TEST CASE 2: Same Project With Different Wording ---")
    paraphrased_details = {
        "title": "Indoor Quadcopter Flight Guidance with Deep Reinforcement Learning",
        "problem_stmt": "Unmanned aerial vehicles operating without satellite GPS signals often crash into moving barriers indoors due to sensor drift.",
        "proposed_soln": "Deploy an actor-critic PPO neural network driven by stereo vision odometry for instant indoor collision evasion.",
        "objectives": "1. Develop binocular visual odometry framework.\n2. Train reinforcement policy in simulated environments.\n3. Keep trajectory deviation under one meter.",
        "key_features": "Live disparity map calculation, stereo vision tracking, collision prevention algorithm, automatic touchdown backup.",
        "methodology": "Synthetic environment domain randomization transferred to hardware using PyTorch and Robot Operating System.",
        "technologies": "Python, PyTorch, AirSim Simulator, ROS, OpenCV",
        "expected_outcomes": "Near 100% collision avoidance in obstacle-rich indoor flights up to 3 meters per second.",
    }

    sub2 = UnderReviewProject(
        student_usn="1CS26STUD02",
        dept_id=dept_cse.id,
        section="CSE-B",
        project_title=paraphrased_details["title"],
        project_details=json.dumps(paraphrased_details),
        status="waiting_review",
        submission_date=datetime.utcnow()
    )
    db.add(sub2)
    db.flush()
    comp_emb2 = generate_embedding(build_composite_text(**paraphrased_details))
    res2 = check_department_similarity(sub2, comp_emb2, db)

    assert_case(
        "Same project with different wording generates high similarity (>= 60%)",
        res2.top_score >= 0.60,
        f"Score: {res2.top_score_percent}, Expected >= 60%, Verdict: {res2.verdict}"
    )

    # ─────────────────────────────────────────────────────────────
    # TEST CASE 3: Same domain but different objectives -> Lower similarity (<= 45%)
    # ─────────────────────────────────────────────────────────────
    print("\n--- TEST CASE 3: Same Domain, Different Objectives ---")
    same_domain_diff_obj = {
        "title": "Drone Battery Thermal Management and Rapid Charging Station",
        "problem_stmt": "Commercial autonomous quadcopters suffer from severe lithium-polymer battery degradation and thermal runaway during high-speed delivery operations.",
        "proposed_soln": "Design a Peltier-cooled smart landing dock with thermoelectric temperature regulation and dynamic CC-CV rapid charge curves.",
        "objectives": "1. Thermally monitor pouch cells during 4C fast-charging.\n2. Prevent temperature exceedance above 45 degrees Celsius.\n3. Reduce dock turnaround recharge cycle to under 12 minutes.",
        "key_features": "Peltier cooling control, automated precision docking mechanism, battery internal resistance estimator, thermal telemetry dashboard.",
        "methodology": "Finite element thermal simulation coupled with microcontroller-driven thermoelectric feedback loops.",
        "technologies": "Embedded C, SolidWorks, MATLAB Simulink, ESP32, Python Dash",
        "expected_outcomes": "Doubled drone battery cycle lifespan and achieved 12-minute rapid recharge safely.",
    }

    sub3 = UnderReviewProject(
        student_usn="1CS26STUD03",
        dept_id=dept_cse.id,
        section="CSE-C",
        project_title=same_domain_diff_obj["title"],
        project_details=json.dumps(same_domain_diff_obj),
        status="waiting_review",
        submission_date=datetime.utcnow()
    )
    db.add(sub3)
    db.flush()
    comp_emb3 = generate_embedding(build_composite_text(**same_domain_diff_obj))
    res3 = check_department_similarity(sub3, comp_emb3, db)

    assert_case(
        "Same domain (drones) but different objectives generates lower similarity (<= 45%)",
        res3.top_score <= 0.45,
        f"Score: {res3.top_score_percent}, Expected <= 45%, Top Match: '{res3.top_matches[0].title[:35]}' ({res3.top_score_percent})"
    )

    # ─────────────────────────────────────────────────────────────
    # TEST CASE 4: Completely unrelated projects -> Low similarity (<= 30%)
    # ─────────────────────────────────────────────────────────────
    print("\n--- TEST CASE 4: Completely Unrelated Projects ---")
    unrelated_details = {
        "title": "Ancient Sanskrit Palm Leaf Manuscript OCR and Restoration",
        "problem_stmt": "Historical Sanskrit palm-leaf manuscripts suffer from severe biological decay, insect holes, and faded Grantha scripts, threatening archival preservation.",
        "proposed_soln": "Implement a multi-spectral image restoration model paired with a fine-tuned Vision Transformer for ancient Brahmi character transliteration.",
        "objectives": "1. Restore faded ink contours via contrastive multi-spectral enhancement.\n2. Segment connected compound ligatures.\n3. Transliterate Grantha script into modern Devanagari Unicode.",
        "key_features": "Multi-spectral restoration filter, ligature segmentation tool, Devanagari dictionary cross-verification.",
        "methodology": "Dual-branch Vision Transformer trained on curated archeological palm-leaf scans with synthetically aged augmentations.",
        "technologies": "Python, PyTorch, HuggingFace ViT, OpenCV, Tesseract",
        "expected_outcomes": "Transliteration accuracy of 94.2% on severely degraded 16th-century palm leaves.",
    }

    sub4 = UnderReviewProject(
        student_usn="1CS26STUD04",
        dept_id=dept_cse.id,
        section="CSE-A",
        project_title=unrelated_details["title"],
        project_details=json.dumps(unrelated_details),
        status="waiting_review",
        submission_date=datetime.utcnow()
    )
    db.add(sub4)
    db.flush()
    comp_emb4 = generate_embedding(build_composite_text(**unrelated_details))
    res4 = check_department_similarity(sub4, comp_emb4, db)

    assert_case(
        "Completely unrelated project generates low similarity (<= 30%)",
        res4.top_score <= 0.30,
        f"Score: {res4.top_score_percent}, Expected <= 30%, Verdict: {res4.verdict}"
    )

    # ─────────────────────────────────────────────────────────────
    # TEST CASE 5: Same technologies but different functionality -> Low or moderate similarity (<= 35%)
    # ─────────────────────────────────────────────────────────────
    print("\n--- TEST CASE 5: Same Technologies, Different Functionality ---")
    # Same tech as identical drone (PyTorch, ROS, OpenCV, Python) but in a completely different domain: Ocean Coral Reef Bleaching
    same_tech_diff_func = {
        "title": "Subsea Coral Reef Bleaching Detection via Underwater Autonomous Vehicle",
        "problem_stmt": "Rising ocean temperatures cause rapid coral reef bleaching that marine biologists cannot survey manually over vast continental shelves.",
        "proposed_soln": "Deploy a deep semantic segmentation network onboard a tethered underwater vehicle to compute percentage coral coverage and live bleaching indices.",
        "objectives": "1. Segment coral species from underwater turbidity.\n2. Quantify bleached surface area per square meter.\n3. Generate geo-tagged reef health maps.",
        "key_features": "Turbidity correction shader, live coral species classifier, geo-referenced benthic survey export.",
        "methodology": "U-Net segmentation backbone trained on oceanographic benthic datasets with chromatic water attenuation adjustment.",
        "technologies": "Python, PyTorch, AirSim, ROS, OpenCV, CUDA",  # Identical tech stack string to Test Case 1
        "expected_outcomes": "Automated survey mapping of 5000 square meters of reef per dive with 91% taxonomic segmentation accuracy.",
    }

    sub5 = UnderReviewProject(
        student_usn="1CS26STUD05",
        dept_id=dept_cse.id,
        section="CSE-B",
        project_title=same_tech_diff_func["title"],
        project_details=json.dumps(same_tech_diff_func),
        status="waiting_review",
        submission_date=datetime.utcnow()
    )
    db.add(sub5)
    db.flush()
    comp_emb5 = generate_embedding(build_composite_text(**same_tech_diff_func))
    res5 = check_department_similarity(sub5, comp_emb5, db)

    assert_case(
        "Same technologies but different functionality generates low/moderate similarity (<= 35%)",
        res5.top_score <= 0.35,
        f"Score: {res5.top_score_percent}, Expected <= 35% (Tech alone does not drive similarity)"
    )

    # ─────────────────────────────────────────────────────────────
    # TEST CASE 6: Empty or incomplete proposal -> Insufficient data warning
    # ─────────────────────────────────────────────────────────────
    print("\n--- TEST CASE 6: Empty / Incomplete Proposal ---")
    incomplete_details = {
        "title": "My Final Year Project Proposal",
        "problem_stmt": "Not specified in synopsis",
        "proposed_soln": "Not specified in synopsis",
        "objectives": "Not specified in synopsis",
        "key_features": "Not specified in synopsis",
        "methodology": "Not specified in synopsis",
        "technologies": "Python, MySQL",
        "expected_outcomes": "Not specified in synopsis",
    }

    sub6 = UnderReviewProject(
        student_usn="1CS26STUD06",
        dept_id=dept_cse.id,
        section="CSE-C",
        project_title=incomplete_details["title"],
        project_details=json.dumps(incomplete_details),
        status="waiting_review",
        submission_date=datetime.utcnow()
    )
    db.add(sub6)
    db.flush()
    comp_emb6 = generate_embedding(build_composite_text(**incomplete_details))
    res6 = check_department_similarity(sub6, comp_emb6, db)

    assert_case(
        "Empty/incomplete proposal triggers insufficient data warning and is NOT auto-rejected",
        res6.is_insufficient_data is True and res6.verdict == "insufficient_data",
        f"Verdict: {res6.verdict}, Verdict Label: {res6.verdict_label}"
    )

    # ─────────────────────────────────────────────────────────────
    # TEST CASE 7: Project compared with itself -> Excluded
    # ─────────────────────────────────────────────────────────────
    print("\n--- TEST CASE 7: Self-Comparison Excluded ---")
    # sub1 compared against department must never have sub1 in its top_matches
    self_match_found = any(m.submission_id == sub1.review_project_id for m in res1.top_matches)
    assert_case(
        "Project is never compared against itself (self-comparison excluded)",
        not self_match_found,
        f"Candidate IDs in matches: {[m.submission_id for m in res1.top_matches]}"
    )

    # ─────────────────────────────────────────────────────────────
    # TEST CASE 8: Project from another department -> Excluded
    # ─────────────────────────────────────────────────────────────
    print("\n--- TEST CASE 8: Department Isolation ---")
    # Create an identical project in ECE Department
    ece_proj = Project(
        student_usn="1EC26REF01",
        project_title=identical_details["title"],
        project_details=json.dumps(identical_details),
        dept_id=dept_ece.id,  # ECE department!
        section="ECE-A",
        academic_year="2026-2027",
        approval_date=datetime.utcnow()
    )
    db.add(ece_proj)
    db.flush()
    emb_ece = Embedding(
        project_id=ece_proj.project_id,
        vector_json=embedding_to_json(generate_embedding(build_composite_text(**identical_details)))
    )
    db.add(emb_ece)
    db.commit()

    # Create submission in ECE
    sub_ece = UnderReviewProject(
        student_usn="1EC26STUD01",
        dept_id=dept_ece.id,
        section="ECE-A",
        project_title="Wireless Sensor Node for Smart Agriculture Irrigation",
        project_details=json.dumps({
            "title": "Wireless Sensor Node for Smart Agriculture Irrigation",
            "problem_stmt": "Farmers overwater crops due to lack of localized real-time soil moisture telemetry, causing root rot.",
            "proposed_soln": "Deploy battery-less RF-harvested soil sensor nodes communicating via LoRaWAN.",
            "objectives": "1. Measure soil matric potential.\n2. Transmit moisture readings every 15 minutes.\n3. Operate without battery replacement.",
            "key_features": "Solar harvesting, LoRa transmitter, capacitive moisture probe.",
            "methodology": "Ultra-low power sleep states with burst transmission.",
            "technologies": "C, LoRaWAN, Semtech SX1262, STM32",
            "expected_outcomes": "35% water savings demonstrated across field trials.",
        }),
        status="waiting_review",
        submission_date=datetime.utcnow()
    )
    db.add(sub_ece)
    db.flush()
    comp_emb_ece = generate_embedding(build_composite_text(**parse_details_json(sub_ece.project_details)))
    res_ece = check_department_similarity(sub_ece, comp_emb_ece, db)

    # Verify that ECE comparison only inspected ECE projects, never CSE projects
    cross_dept_matches = [m for m in res_ece.top_matches if m.department_code != "ECE"]
    assert_case(
        "Project from another department is excluded (strict department isolation)",
        len(cross_dept_matches) == 0,
        f"Matches found: {len(res_ece.top_matches)} (all in ECE, zero in CSE)"
    )

    # ─────────────────────────────────────────────────────────────
    # CLEANUP TEST DATA
    # ─────────────────────────────────────────────────────────────
    test_sub_ids = [sub1.review_project_id, sub2.review_project_id, sub3.review_project_id,
                    sub4.review_project_id, sub5.review_project_id, sub6.review_project_id, sub_ece.review_project_id]
    db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id.in_(test_sub_ids)).delete(synchronize_session=False)

    test_proj_ids = [ref_proj1.project_id, ece_proj.project_id]
    db.query(Embedding).filter(Embedding.project_id.in_(test_proj_ids)).delete(synchronize_session=False)
    db.query(Project).filter(Project.project_id.in_(test_proj_ids)).delete(synchronize_session=False)

    test_usns = ["1CS26REF01", "1CS26STUD01", "1CS26STUD02", "1CS26STUD03", "1CS26STUD04", "1CS26STUD05", "1CS26STUD06", "1EC26REF01", "1EC26STUD01"]
    db.query(Student).filter(Student.usn.in_(test_usns)).delete(synchronize_session=False)
    db.commit()

    db.close()

    print("\n" + "=" * 75)
    print(f"TEST RESULTS: {passed} / {total} TESTS PASSED ({passed/total*100:.1f}%)")
    print("=" * 75)
    return passed == total

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
