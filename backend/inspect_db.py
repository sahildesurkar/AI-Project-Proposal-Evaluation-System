import json
from database import SessionLocal
from models import Project, UnderReviewProject, Embedding, SimilarityReport, Student, Faculty, Department

db = SessionLocal()

print('=== DEPARTMENTS ===')
for d in db.query(Department).all():
    print(f'Dept id={d.id}, name={d.department_name}, code={d.department_code}')

print('\n=== STUDENTS ===')
for s in db.query(Student).all():
    print(f'Student id={s.student_id}, usn={s.usn}, name={s.name}, dept_id={s.dept_id}, project_id={s.project_id}')

print('\n=== PROJECTS (Approved) ===')
approved_projects = db.query(Project).all()
print(f'Total approved projects: {len(approved_projects)}')
for p in approved_projects:
    print(f'Project id={p.project_id}, usn={p.student_usn}, title={p.project_title}, dept_id={p.dept_id}')

print('\n=== UNDER REVIEW PROJECTS ===')
review_projects = db.query(UnderReviewProject).all()
print(f'Total under review projects: {len(review_projects)}')
for r in review_projects:
    print(f'Review id={r.review_project_id}, usn={r.student_usn}, title={r.project_title}, dept_id={r.dept_id}, status={r.status}, score={r.similarity_score}')

print('\n=== EMBEDDINGS ===')
embeddings = db.query(Embedding).all()
print(f'Total embeddings: {len(embeddings)}')
for e in embeddings:
    print(f'Embedding id={e.id}, project_id={e.project_id}, review_project_id={e.review_project_id}')

print('\n=== SIMILARITY REPORTS ===')
reports = db.query(SimilarityReport).all()
print(f'Total reports: {len(reports)}')
for rep in reports:
    print(f'Report id={rep.id}, project_id={rep.project_id}, review_project_id={rep.review_project_id}, score={rep.top_score}, verdict={rep.verdict}')
    if rep.top_matches_json:
        try:
            matches = json.loads(rep.top_matches_json)
            for m in matches[:3]:
                print(f"   -> Match: id={m.get('project_id')}, title={m.get('title')}, score={m.get('similarity_score')}")
        except Exception as ex:
            print('   -> Match parse error:', ex)

db.close()
