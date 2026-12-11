"""
test_exact_threshold_cases.py
───────────────────────────────
Verifies the mandatory boundary threshold cases:
  1. 100.0% similarity -> Automatically Rejected (status: 'rejected_by_ai', queue_position: None)
  2. 83.2% similarity  -> Automatically Rejected (status: 'rejected_by_ai', queue_position: None)
  3. 60.0% similarity  -> Automatically Rejected (status: 'rejected_by_ai', queue_position: None)
  4. 59.9% similarity  -> AI Approved and forwarded to faculty (status: 'ai_approved', queue_position: assigned)
  5. 0.0% similarity   -> AI Approved and forwarded to faculty (status: 'ai_approved', queue_position: assigned)
  6. Verified that AI-rejected submissions NEVER appear in the faculty pending review queue.
"""

import sys
import os

backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import SessionLocal
from models import Department, Student, Faculty, UnderReviewProject
from services.similarity_service import classify_score
from routers.submissions import get_fifo_queue_position
from routers.faculty import list_faculty_submissions
from core.config import settings


def run_threshold_tests():
    print("=" * 70)
    print("EXACT SIMILARITY THRESHOLD & QUEUE ELIGIBILITY VERIFICATION")
    print("=" * 70)

    test_cases = [
        {"score": 1.0,    "pct": "100.0%", "expected_verdict": "rejected_by_ai", "expected_approved": False},
        {"score": 0.832,  "pct": "83.2%",  "expected_verdict": "rejected_by_ai", "expected_approved": False},
        {"score": 0.60,   "pct": "60.0%",  "expected_verdict": "rejected_by_ai", "expected_approved": False},
        {"score": 0.599,  "pct": "59.9%",  "expected_verdict": "similar",        "expected_approved": True},
        {"score": 0.0,    "pct": "0.0%",   "expected_verdict": "unique",         "expected_approved": True},
    ]

    print("\n--- 1. Testing classify_score() at exact boundary values ---")
    for tc in test_cases:
        score = tc["score"]
        # test with both is_insufficient=False and is_insufficient=True
        verdict_normal, label_normal = classify_score(score, is_insufficient=False)
        verdict_insuff, label_insuff = classify_score(score, is_insufficient=True)

        print(f"Case: {tc['pct']} (score={score})")
        print(f"  Standard verdict:      {verdict_normal} -> {label_normal}")
        print(f"  Insufficient verdict:  {verdict_insuff} -> {label_insuff}")

        if not tc["expected_approved"]:
            assert verdict_normal == "rejected_by_ai", f"Expected rejected_by_ai, got {verdict_normal}"
            assert verdict_insuff == "rejected_by_ai", f"High similarity MUST NOT be overridden by is_insufficient! Got {verdict_insuff}"
            print(f"  --> [PASS] {tc['pct']} is STRICTLY AUTOMATICALLY REJECTED BY AI.")
        else:
            assert verdict_normal != "rejected_by_ai", f"{tc['pct']} must NOT be rejected by AI!"
            print(f"  --> [PASS] {tc['pct']} is ELIGIBLE FOR FACULTY REVIEW (AI Approved).")

    print("\n--- 2. Testing Database Records & Queue Position Allocation ---")
    db = SessionLocal()
    fac = db.query(Faculty).filter(Faculty.dept_id == 1).first()

    # Query pending FIFO queue
    pending_subs = list_faculty_submissions(
        section_name=None,
        academic_year=None,
        semester=None,
        status_filter="fifo_queue",
        db=db,
        current_faculty=fac,
    )

    print(f"Total proposals returned in Faculty FIFO Pending Queue: {len(pending_subs)}")
    for s in pending_subs:
        print(f"  - Queue #{s.queue_position} | ID #{s.id} | Score: {s.top_score_percent} | Status: {s.status} | Title: {s.title[:40]}")
        # Assertion 1: Proposal must be ai_approved
        assert s.status == "ai_approved", f"Only AI-approved submissions can be in queue, got {s.status}"
        # Assertion 2: Score must be < 60%
        score_val = float(s.top_score_percent.replace("%", "")) if s.top_score_percent else 0.0
        assert score_val < 60.0, f"Submission with score {score_val}% must NEVER appear in pending queue!"
        # Assertion 3: Must have a valid FIFO queue position >= 1
        assert s.queue_position is not None and s.queue_position >= 1, "Queue position must be assigned!"

    print("\n--- 3. Testing get_fifo_queue_position() Safety on All Database Records ---")
    all_under = db.query(UnderReviewProject).all()
    for u in all_under:
        pos = get_fifo_queue_position(u, db)
        score_val = (u.similarity_score or 0.0) * 100.0
        if u.status == "rejected_by_ai" or score_val >= 60.0:
            assert pos is None, f"Rejected proposal ID #{u.review_project_id} (score {score_val:.1f}%) received queue position #{pos}! Must be None!"
            print(f"  [PASS] ID #{u.review_project_id:2d} (Score {score_val:5.1f}%, Status: {u.status:<20}) -> Queue Position: None (Correct)")
        elif u.status == "ai_approved" and score_val < 60.0:
            assert pos is not None, f"AI-approved proposal ID #{u.review_project_id} should have a queue position!"
            print(f"  [PASS] ID #{u.review_project_id:2d} (Score {score_val:5.1f}%, Status: {u.status:<20}) -> Queue Position: #{pos} (Correct)")

    db.close()
    print("\n" + "=" * 70)
    print("ALL THRESHOLD & QUEUE VALIDATION TESTS PASSED (100.0%)!")
    print("=" * 70)


if __name__ == "__main__":
    run_threshold_tests()
