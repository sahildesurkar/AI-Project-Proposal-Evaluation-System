"""
correct_existing_records.py
─────────────────────────────
Audits existing records in `under_review_projects` and enforces strict status consistency:
  - Any proposal with similarity >= 60.0% MUST be 'rejected_by_ai'.
  - Any proposal with similarity < 60.0% and not faculty-decided/withdrawn MUST be 'ai_approved'.
  - Preserves similarity reports, matches, and rejection metadata.
  - Clears review locks for AI-rejected proposals so they never appear in faculty review queue.
"""

import sys
import os
from datetime import datetime

backend_dir = os.path.dirname(os.path.abspath(__file__))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from database import SessionLocal
from models import UnderReviewProject, SimilarityReport
from core.config import settings


def correct_records():
    db = SessionLocal()
    print("=" * 70)
    print("AUDITING & CORRECTING EXISTING UNDER_REVIEW_PROJECTS RECORDS")
    print("=" * 70)

    records = db.query(UnderReviewProject).all()
    corrected_to_rejected = []
    corrected_to_approved = []

    threshold = settings.SIMILARITY_REJECTION_THRESHOLD  # 60.0

    for sub in records:
        score = sub.similarity_score or 0.0
        score_pct = round(score * 100.0, 1)

        if score_pct >= threshold:
            # Must be rejected_by_ai!
            if sub.status != "rejected_by_ai" and sub.status not in ("withdrawn", "rejected_by_faculty"):
                old_status = sub.status
                sub.status = "rejected_by_ai"
                sub.rejection_type = "AI Automatic Rejection"
                if not sub.rejection_timestamp:
                    sub.rejection_timestamp = datetime.utcnow()
                if not sub.rejection_reason:
                    sub.rejection_reason = (
                        f"Your project has been automatically rejected because its similarity score is {score_pct:.1f}%, "
                        f"which meets or exceeds the allowed {threshold:.0f}% threshold. "
                        "Please review the similarity report and submit a substantially different project proposal."
                    )
                # Release any review locks
                sub.review_locked_by = None
                sub.review_locked_at = None

                # Update report verdict
                rep = db.query(SimilarityReport).filter(SimilarityReport.review_project_id == sub.review_project_id).first()
                if rep:
                    rep.verdict = "rejected_by_ai"

                corrected_to_rejected.append({
                    "id": sub.review_project_id,
                    "title": sub.project_title,
                    "score": f"{score_pct:.1f}%",
                    "old_status": old_status,
                    "new_status": "rejected_by_ai",
                })
        else:
            # Score < 60%
            if sub.status in ("waiting_review", "submitted"):
                old_status = sub.status
                sub.status = "ai_approved"
                corrected_to_approved.append({
                    "id": sub.review_project_id,
                    "title": sub.project_title,
                    "score": f"{score_pct:.1f}%",
                    "old_status": old_status,
                    "new_status": "ai_approved",
                })

    db.commit()

    print(f"\n[Summary] Total records audited: {len(records)}")
    print(f"  - Corrected to 'rejected_by_ai' (score >= 60%): {len(corrected_to_rejected)}")
    for item in corrected_to_rejected:
        print(f"    * ID #{item['id']} ('{item['title'][:40]}...') | Score: {item['score']} | {item['old_status']} -> {item['new_status']}")

    print(f"  - Corrected to 'ai_approved' (score < 60%): {len(corrected_to_approved)}")
    for item in corrected_to_approved:
        print(f"    * ID #{item['id']} ('{item['title'][:40]}...') | Score: {item['score']} | {item['old_status']} -> {item['new_status']}")

    print("\n[Audit of Current Database Records]:")
    all_current = db.query(UnderReviewProject).order_by(UnderReviewProject.review_project_id.asc()).all()
    for s in all_current:
        sc = f"{s.similarity_score * 100:.1f}%" if s.similarity_score is not None else "N/A"
        print(f"  ID #{s.review_project_id:2d} | Score: {sc:>7} | Status: {s.status:<20} | Title: {s.project_title[:45]}")

    db.close()
    print("=" * 70)
    print("DATABASE CORRECTION COMPLETE!")
    print("=" * 70)


if __name__ == "__main__":
    correct_records()
