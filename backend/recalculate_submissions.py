"""
backend/recalculate_submissions.py
──────────────────────────────────
Recalculates embeddings, section breakdowns, and similarity reports for
the three real submissions using the fixed similarity detection engine.
"""

import sys
import os
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import SessionLocal
from models import UnderReviewProject, Embedding, SimilarityReport, Project
from services.nlp_service import build_composite_text, generate_embedding, embedding_to_json
from services.similarity_service import check_department_similarity, parse_details_json

db = SessionLocal()

print("=" * 70)
print("RECALCULATING SIMILARITY FOR REAL SUBMISSIONS (5, 6, 7)")
print("=" * 70)

submission_ids = [5, 6, 7]

for sid in submission_ids:
    sub = db.query(UnderReviewProject).filter(UnderReviewProject.review_project_id == sid).first()
    if not sub:
        print(f"Submission #{sid} not found in database.")
        continue

    old_score = sub.similarity_score
    old_status = sub.status

    details = parse_details_json(sub.project_details)

    # 1. Regenerate clean composite text without placeholder pollution
    comp_text = build_composite_text(
        title=sub.project_title,
        problem_stmt=details.get("problem_stmt", ""),
        objectives=details.get("objectives", ""),
        proposed_soln=details.get("proposed_soln", ""),
        methodology=details.get("methodology", ""),
        technologies=details.get("technologies", ""),
        key_features=details.get("key_features", ""),
        expected_outcomes=details.get("expected_outcomes", "")
    )
    new_vector = generate_embedding(comp_text)

    # 2. Update Embedding record
    emb = db.query(Embedding).filter(Embedding.review_project_id == sid).first()
    if emb:
        emb.vector_json = embedding_to_json(new_vector)
    else:
        emb = Embedding(review_project_id=sid, vector_json=embedding_to_json(new_vector))
        db.add(emb)
    db.commit()

    # 3. Re-run Department-Wide Similarity Check
    sim_res = check_department_similarity(
        new_submission=sub,
        new_composite_embedding=new_vector,
        db=db,
        top_k=5
    )

    # 4. Update SimilarityReport record
    rep = db.query(SimilarityReport).filter(SimilarityReport.review_project_id == sid).first()
    matches_json = json.dumps([m.model_dump() for m in sim_res.top_matches])
    if rep:
        rep.top_score = sim_res.top_score
        rep.top_matches_json = matches_json
        rep.verdict = sim_res.verdict
    else:
        rep = SimilarityReport(
            review_project_id=sid,
            top_score=sim_res.top_score,
            top_matches_json=matches_json,
            verdict=sim_res.verdict
        )
        db.add(rep)

    # 5. Update submission status based on validated similarity score
    sub.similarity_score = sim_res.top_score
    if sim_res.top_score >= 0.60 and not sim_res.is_insufficient_data:
        sub.status = "rejected_by_ai"
        sub.rejection_type = "AI Automatic Rejection"
    else:
        # If it was rejected by AI due to the bug, restore to waiting_review (or keep withdrawn if withdrawn)
        if sub.status == "rejected_by_ai":
            sub.status = "waiting_review"
            sub.rejection_reason = None
            sub.rejection_type = None
            sub.rejection_timestamp = None

    db.commit()

    print(f"\n[SUBMISSION #{sid}] {sub.project_title[:55]}...")
    print(f"  Old Score: {old_score * 100:.1f}% ({old_status})")
    print(f"  New Score: {sim_res.top_score * 100:.1f}% -> Status: {sub.status} (Verdict: {sim_res.verdict})")
    print(f"  Compared Candidates Evaluated: {sim_res.candidates_count}")
    if sim_res.top_matches:
        top_m = sim_res.top_matches[0]
        print(f"  Top Match: #{top_m.submission_id} '{top_m.title[:45]}...' ({top_m.similarity_percent})")
        if top_m.breakdown:
            b = top_m.breakdown
            print(f"    - Problem Statement:  {f'{b.problem_stmt_score*100:.1f}%' if b.problem_stmt_score is not None else 'N/A'}")
            print(f"    - Proposed Solution:  {f'{b.proposed_soln_score*100:.1f}%' if b.proposed_soln_score is not None else 'N/A'}")
            print(f"    - Main Objectives:    {f'{b.objectives_score*100:.1f}%' if b.objectives_score is not None else 'N/A'}")
            print(f"    - Key Features:       {f'{b.key_features_score*100:.1f}%' if b.key_features_score is not None else 'N/A'}")
            print(f"    - Methodology:        {f'{b.methodology_score*100:.1f}%' if b.methodology_score is not None else 'N/A'}")
            print(f"    - Expected Outcomes:  {f'{b.expected_outcomes_score*100:.1f}%' if b.expected_outcomes_score is not None else 'N/A'}")
            print(f"    - Technologies Used:  {f'{b.technologies_score*100:.1f}%' if b.technologies_score is not None else 'N/A'}")

db.close()
print("\n" + "=" * 70)
print("RECALCULATION COMPLETE")
print("=" * 70)
