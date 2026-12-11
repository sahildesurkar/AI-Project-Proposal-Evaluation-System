"""
migrate_and_seed.py
───────────────────
Initializes the clean MySQL database schema:
  - departments & sections
  - users (admins, faculty)
  - students (with project_id referencing approved projects)
  - projects (approved projects catalog)
  - under_review_projects (proposals pending review / rejected)
  - embeddings, similarity_reports, faculty_reviews
  - seeds admin, faculty, departments, and ~20 reference approved projects with Sentence-BERT embeddings.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy import inspect, text
from database import Base, SessionLocal, engine
from core.security import hash_password
from models import (
    Department,
    Embedding,
    FacultyProfile,
    FacultySection,
    Project,
    Section,
    Student,
    UnderReviewProject,
    User,
)
from services.nlp_service import (
    build_composite_text,
    embedding_to_json,
    generate_embedding,
    load_model,
)

SAMPLE_APPROVED_PROJECTS = [
    {
        "title": "AI-Based Disease Prediction System",
        "problem": "Patients in rural areas lack access to medical diagnosis. Doctors are unavailable or overloaded. This project builds an ML-based disease prediction system using symptoms entered by the user.",
        "objectives": "1. Collect symptom-disease dataset. 2. Train classification model. 3. Build web interface. 4. Provide prediction with confidence score.",
        "solution": "Use Random Forest or Naive Bayes classifier trained on a medical symptom dataset. Deploy as a Flask web app.",
        "features": "Symptom checker, disease probability ranking, hospital locator.",
        "tech": "Python, Scikit-learn, Flask, React, MySQL",
    },
    {
        "title": "Student Attendance Management Using Face Recognition",
        "problem": "Manual attendance recording in classrooms is time-consuming and error-prone. Faculty spend significant time marking attendance instead of teaching.",
        "objectives": "1. Capture classroom images. 2. Detect and recognize faces. 3. Mark attendance automatically. 4. Generate reports.",
        "solution": "Use OpenCV and face_recognition library to identify students. Store attendance in MySQL.",
        "features": "Real-time webcam detection, automated CSV export, proxy detection.",
        "tech": "Python, OpenCV, dlib, FastAPI, MySQL",
    },
    {
        "title": "E-Commerce Platform for Local Farmers",
        "problem": "Small-scale farmers cannot directly sell their produce to consumers. They depend on middlemen who take large commissions, reducing farmer income.",
        "objectives": "1. Create marketplace for farmers. 2. Enable direct buyer-seller interaction. 3. Provide payment gateway integration. 4. Manage product listings.",
        "solution": "Build a React frontend with Node.js backend. Integrate Razorpay for payments.",
        "features": "Direct bidding, multilingual UI, crop price telemetry.",
        "tech": "React, Node.js, Express, MySQL, Razorpay",
    },
    {
        "title": "Smart Traffic Light Control System Using IoT",
        "problem": "Fixed-timer traffic lights cause unnecessary waiting even when roads are empty. This wastes fuel and increases pollution.",
        "objectives": "1. Detect vehicle count at intersections. 2. Dynamically adjust signal timing. 3. Reduce average waiting time.",
        "solution": "Use IoT sensors and camera-based vehicle detection. Control signals via Arduino/Raspberry Pi.",
        "features": "Dynamic timer allocation, emergency vehicle override, smog sensors.",
        "tech": "Raspberry Pi, Python, OpenCV, MQTT, React",
    },
    {
        "title": "Online Library Management System",
        "problem": "College libraries still rely on manual book-issue and return processes. Students waste time standing in queues and librarians manually track records.",
        "objectives": "1. Digitize book catalogue. 2. Online book issue and return. 3. Send due-date reminders. 4. Generate fine reports.",
        "solution": "PHP with MySQL backend. Bootstrap frontend. Email notification via SMTP.",
        "features": "Barcode scanning, automated overdue fines, reservation queue.",
        "tech": "PHP, MySQL, Bootstrap, PHPMailer",
    },
    {
        "title": "Fake News Detection Using NLP",
        "problem": "Misinformation spreads rapidly on social media. Users cannot distinguish reliable news from fabricated stories.",
        "objectives": "1. Collect labeled news dataset. 2. Preprocess text. 3. Train binary classifier. 4. Provide browser extension for real-time detection.",
        "solution": "Use TF-IDF or BERT embeddings with Logistic Regression / LSTM classifier.",
        "features": "Chrome extension, credibility score, source verification badge.",
        "tech": "Python, PyTorch, HuggingFace, FastAPI, Chrome Extension API",
    },
    {
        "title": "Mental Health Chatbot Using NLP",
        "problem": "Students and young adults face mental health challenges but hesitate to seek professional help due to stigma or cost.",
        "objectives": "1. Build conversational chatbot. 2. Provide empathetic responses. 3. Recommend professional help when needed.",
        "solution": "Use Rasa or Dialogflow. Fine-tune a small language model on mental health conversations.",
        "features": "Mood tracker, daily sentiment check, emergency helpline trigger.",
        "tech": "Python, Rasa, FastAPI, React",
    },
    {
        "title": "Crop Disease Detection Using CNN",
        "problem": "Farmers lose significant crop yield due to undetected plant diseases. Early detection through images can prevent widespread crop loss.",
        "objectives": "1. Collect plant disease image dataset. 2. Train CNN model. 3. Build mobile-friendly interface. 4. Provide treatment recommendations.",
        "solution": "Use MobileNet or VGG16 pre-trained model fine-tuned on PlantVillage dataset.",
        "features": "Leaf image upload, disease classification, chemical remedy advisor.",
        "tech": "Python, TensorFlow, Keras, FastAPI, React",
    },
    {
        "title": "Resume Screening System Using Machine Learning",
        "problem": "HR teams manually review hundreds of resumes for each job posting, which is time-consuming and inconsistent.",
        "objectives": "1. Parse resume text. 2. Extract skills and experience. 3. Match with job description. 4. Rank candidates.",
        "solution": "Use NLP (spaCy) for entity extraction. Cosine similarity for matching resumes to job descriptions.",
        "features": "PDF resume parsing, skill matching score, candidate rank leaderboard.",
        "tech": "Python, spaCy, Sentence-BERT, FastAPI, React",
    },
    {
        "title": "Water Quality Monitoring Using IoT",
        "problem": "Contaminated water sources in rural areas cause disease outbreaks. There is no real-time monitoring system to detect water quality issues early.",
        "objectives": "1. Install IoT sensors for pH, turbidity, and temperature. 2. Send data to cloud. 3. Alert authorities on anomaly detection.",
        "solution": "Arduino sensors + ESP8266 Wi-Fi module. Data stored in Firebase. Alert via SMS using Twilio.",
        "features": "Real-time water purity metrics, automated valve shutdown, SMS alerts.",
        "tech": "Arduino, ESP8266, IoT Sensors, Twilio, Python",
    },
    {
        "title": "Automated Campus Water Recycling Monitor",
        "problem": "Water wastage in university hostels is unmonitored. Real-time water tank levels and leakages are difficult to track manually.",
        "objectives": "1. Measure water flow with IoT sensors. 2. Cloud analytics dashboard. 3. Anomaly alert.",
        "solution": "ESP32 microcontrollers with ultrasonic sensors sending telemetry to FastAPI backend.",
        "features": "Flow rate sensor, tank level telemetry, leak alert notifications.",
        "tech": "ESP32, FastAPI, React, MySQL",
    },
    {
        "title": "Smart Surveillance Drone using Deep Learning",
        "problem": "Unauthorized trespassers in sensitive zones are difficult to monitor with static cameras. Manual guard patrolling is inefficient and slow to respond.",
        "objectives": "1. Deploy autonomous aerial drone. 2. Real-time intruder detection. 3. Immediate security alerts with GPS coordinates.",
        "solution": "Use YOLOv8 computer vision model on drone onboard compute unit with 4G telemetry.",
        "features": "Object detection, aerial GPS geotagging, night-vision infrared camera.",
        "tech": "YOLOv8, PyTorch, ROS, FastAPI",
    },
    {
        "title": "Decentralized Credential Verification on Blockchain",
        "problem": "Fake educational degrees and certificates are widespread and difficult for employers to verify quickly without contacting universities.",
        "objectives": "1. Issue verifiable diplomas on Ethereum. 2. Provide instant verification portal. 3. Eliminate credential forgery.",
        "solution": "Smart contracts on Polygon with IPFS storage for hashed transcripts.",
        "features": "QR code diploma verification, tamper-proof blockchain storage, MetaMask login.",
        "tech": "Solidity, Polygon, IPFS, ethers.js, React",
    },
    {
        "title": "Autonomous Ground Rover for Precision Agriculture",
        "problem": "Weed growth in farmlands degrades crop yield, while excessive pesticide spraying causes environmental contamination.",
        "objectives": "1. Build autonomous solar rover. 2. Identify weeds using camera vision. 3. Spray micro-doses of herbicide directly on weeds.",
        "solution": "Raspberry Pi with Edge TPU running MobileNet weed classification directing targeted solenoid sprayers.",
        "features": "Solar battery recharge, optical weed targeting, autonomous waypoint navigation.",
        "tech": "Raspberry Pi, Coral Edge TPU, Python, OpenCV",
    },
    {
        "title": "Secure Cloud Storage with End-to-End Encryption",
        "problem": "Public cloud storage providers have access to user files, posing severe confidentiality risks for sensitive student and faculty documents.",
        "objectives": "1. Client-side AES-256 file encryption before upload. 2. Zero-knowledge authentication. 3. Encrypted document sharing.",
        "solution": "WebCrypto API encrypting files in the browser before streaming chunks to backend object storage.",
        "features": "Zero-knowledge architecture, client-side AES encryption, password-protected download links.",
        "tech": "React, WebCrypto, FastAPI, MinIO, MySQL",
    },
]


def run_init_and_seed():
    print("=" * 65)
    print("  Initializing Database & Seeding Clean Schema")
    print("=" * 65)

    # 1. Create all tables
    print("[1/6] Creating all database tables via SQLAlchemy metadata...")
    Base.metadata.create_all(bind=engine)
    print("      Tables created successfully.")

    db = SessionLocal()
    try:
        # 2. Seed CSE Department & Sections
        print("[2/6] Seeding Department (CSE) and Sections...")
        cse = db.query(Department).filter(Department.department_code == "CSE").first()
        if not cse:
            cse = Department(
                department_name="Computer Science & Engineering",
                department_code="CSE",
                description="Department of Computer Science and Engineering",
                is_active=True,
            )
            db.add(cse)
            db.commit()
            db.refresh(cse)
            print("      Created Department: CSE")

        for sec_name in ["CSE-A", "CSE-B", "CSE-C"]:
            sec = db.query(Section).filter(Section.department_id == cse.id, Section.section_name == sec_name).first()
            if not sec:
                db.add(Section(
                    department_id=cse.id,
                    section_name=sec_name,
                    academic_year="2026-2027",
                    semester="5",
                    is_active=True,
                ))
        db.commit()
        print("      Created Sections: CSE-A, CSE-B, CSE-C")

        # 3. Seed System Administrator
        print("[3/6] Seeding System Administrator account...")
        admin = db.query(User).filter(User.email == "admin@similarity.app").first()
        if not admin:
            admin = User(
                name="System Administrator",
                email="admin@similarity.app",
                password=hash_password("Admin@1234"),
                role="admin",
                is_verified=True,
                is_active=True,
            )
            db.add(admin)
            db.commit()
            print("      Created Admin: admin@similarity.app / Admin@1234")

        # 4. Seed Faculty Account
        print("[4/6] Seeding Department Faculty account...")
        fac = db.query(User).filter(User.email == "prof_cse@college.edu").first()
        if not fac:
            fac = User(
                name="Dr. Ramesh Kumar",
                email="prof_cse@college.edu",
                password=hash_password("FacultyPass@123"),
                role="faculty",
                is_verified=True,
                is_active=True,
            )
            db.add(fac)
            db.commit()
            db.refresh(fac)

            fac_prof = FacultyProfile(
                user_id=fac.id,
                department_id=cse.id,
                faculty_id="FAC_CSE_01",
                permission_level="department",
                is_active=True,
            )
            db.add(fac_prof)
            db.commit()
            print("      Created Faculty: prof_cse@college.edu / FacultyPass@123")

        # 5. Load Sentence-BERT Model
        print("[5/6] Preloading Sentence-BERT model for vector generation...")
        load_model()

        # 6. Seed Reference Approved Projects into `projects`
        print("[6/6] Seeding Reference Approved Projects with Sentence-BERT vectors...")
        for idx, item in enumerate(SAMPLE_APPROVED_PROJECTS, start=1):
            usn = f"1NH23CS{idx:03d}"
            email = f"student_{usn.lower()}@college.edu"
            
            # Check if student exists
            stu = db.query(Student).filter(Student.usn == usn).first()
            if not stu:
                stu = Student(
                    usn=usn,
                    name=f"Senior Scholar {idx:02d}",
                    section="CSE-A" if idx % 2 == 1 else "CSE-B",
                    email=email,
                    password_hash=hash_password("StudentPass@123"),
                    dept_id=cse.id,
                    project_id=None,  # updated right below
                    academic_year="2026-2027",
                    semester="5",
                )
                db.add(stu)
                db.commit()
                db.refresh(stu)

                # Also add user for auth parity
                if not db.query(User).filter(User.email == email).first():
                    db.add(User(
                        usn=usn,
                        name=stu.name,
                        email=email,
                        password=stu.password_hash,
                        role="student",
                        is_verified=True,
                        is_active=True,
                    ))
                    db.commit()

            # Check if project already exists
            proj = db.query(Project).filter(Project.student_usn == usn).first()
            if not proj:
                details_dict = {
                    "problem_stmt": item["problem"],
                    "objectives": item["objectives"],
                    "proposed_soln": item["solution"],
                    "key_features": item.get("features", ""),
                    "technologies": item.get("tech", ""),
                }
                proj = Project(
                    student_usn=usn,
                    project_title=item["title"],
                    project_details=json.dumps(details_dict),
                    dept_id=cse.id,
                    section=stu.section,
                    academic_year="2026-2027",
                    semester="5",
                )
                db.add(proj)
                db.commit()
                db.refresh(proj)

                # Set student's approved project_id
                stu.project_id = proj.project_id
                db.commit()

                # Generate and store embedding
                composite_text = build_composite_text(
                    title=proj.project_title,
                    problem_stmt=item["problem"],
                    objectives=item["objectives"],
                    proposed_soln=item["solution"],
                    key_features=item.get("features", ""),
                    technologies=item.get("tech", ""),
                )
                emb_vec = generate_embedding(composite_text)
                db.add(Embedding(
                    project_id=proj.project_id,
                    review_project_id=None,
                    vector_json=embedding_to_json(emb_vec),
                ))
                db.commit()
                print(f"      [Seeded Project #{proj.project_id}] '{proj.project_title}' -> Student {usn}")

        print("=" * 65)
        print("  Database Initialization & Seeding Complete!")
        print("=" * 65)
    except Exception as e:
        db.rollback()
        print(f"[Error] Initialization failed: {e}")
        raise e
    finally:
        db.close()


if __name__ == "__main__":
    run_init_and_seed()
