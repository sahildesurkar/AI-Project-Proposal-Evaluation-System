"""
database_reset_and_seed.py
──────────────────────────
Recreates the clean 10-table schema in MySQL and seeds:
1. Department: CSE
2. Sections: CSE-A, CSE-B, CSE-C
3. HOD account: hod_cse@college.edu / HodPass@123 (HOD_CSE_01)
4. Faculty account: prof_cse@college.edu / FacultyPass@123 (FAC_CSE_01 - Department level)
5. Faculty account: prof_sec@college.edu / FacultyPass@123 (FAC_CSE_02 - Section level: CSE-A, CSE-B)
6. 15 Reference Approved Projects in `projects` table with structured key points
7. Pre-computed 384-d Sentence-BERT vector embeddings in `embeddings` table
"""

import json
from datetime import datetime
from sqlalchemy import text
from database import engine, Base, SessionLocal
from core.security import hash_password
from models import (
    Department,
    Section,
    Student,
    Faculty,
    HOD,
    Project,
    UnderReviewProject,
    Embedding,
    SimilarityReport,
    FacultyReview,
)
from services.nlp_service import (
    build_composite_text,
    embedding_to_json,
    generate_embedding,
    get_model,
)

REFERENCE_PROJECTS = [
    {
        "title": "AI-Based Disease Prediction System",
        "problem_stmt": "Early detection of multiple lifestyle and chronic diseases remains challenging in primary healthcare due to fragmented patient medical history and symptom overlap.",
        "objectives": "Develop a multi-disease risk assessment model trained on standardized electronic health records to provide probabilistic diagnosis indicators.",
        "proposed_soln": "An intelligent predictive health platform utilizing machine learning classifiers (Random Forest, XGBoost) to predict patient risk profiles from symptom questionnaires.",
        "methodology": "Data preprocessing, feature selection with mutual information, model training with hyperparameter tuning, and cross-validation against clinical datasets.",
        "technologies": "Python, Scikit-learn, XGBoost, Pandas, FastAPI, React",
        "key_features": "Multi-disease risk scoring, interactive symptom checker, dynamic confidence calibration, PDF health summary reports",
        "keywords": "Machine Learning, Healthcare AI, Disease Prediction, Random Forest, Diagnostic Classification",
        "expected_outcomes": "Above 88% diagnostic accuracy across five target disease categories.",
    },
    {
        "title": "Student Attendance Management Using Face Recognition",
        "problem_stmt": "Manual roll-call and paper attendance registers waste significant lecture time and are vulnerable to proxy attendance.",
        "objectives": "Automate classroom attendance recording accurately in real time using edge cameras and deep facial embeddings.",
        "proposed_soln": "Contactless computer vision attendance system leveraging MTCNN for face detection and FaceNet embeddings with cosine similarity distance thresholding.",
        "methodology": "Video stream ingestion, multi-task cascade face detection, facial alignment, 128-d embedding extraction, and nearest-neighbor student USN matching.",
        "technologies": "Python, OpenCV, MTCNN, FaceNet, PyTorch, MySQL, Streamlit",
        "key_features": "Real-time face detection, proxy prevention with liveness checks, automated daily Excel exports, instant faculty alerts",
        "keywords": "Computer Vision, Facial Recognition, Deep Learning, Attendance Automation, OpenCV",
        "expected_outcomes": "Accurate student logging in under 3 seconds per student with zero proxy attendance.",
    },
    {
        "title": "E-Commerce Platform for Local Farmers",
        "problem_stmt": "Smallholder farmers face steep exploitation by supply chain middlemen, receiving less than 30% of final retail commodity prices.",
        "objectives": "Directly link agricultural producers with urban consumers and restaurant cooperatives via a transparent digital marketplace.",
        "proposed_soln": "Direct farm-to-table web platform with fair-pricing algorithms, geo-clustered bulk logistics, and automated digital payments.",
        "methodology": "Agile software engineering, relational transactional schema, REST API development, and GPS distance-based delivery scheduling.",
        "technologies": "React.js, Node.js, Express, MySQL, TailwindCSS, Razorpay API",
        "key_features": "Farmer product catalog, localized geo-fenced ordering, transparent pricing dashboard, multilingual farmer interface",
        "keywords": "E-Commerce, Agritech, Supply Chain, Web Application, Direct Marketplace",
        "expected_outcomes": "Elimination of intermediate commission fees and a 25% average income increase for participating farmers.",
    },
    {
        "title": "Smart Traffic Light Control System Using IoT",
        "problem_stmt": "Fixed-timer traffic lights cause severe congestion and unnecessary idling at asymmetric intersections during peak hours.",
        "objectives": "Dynamically adjust traffic signal green-light duration in real time based on observed live vehicle density per lane.",
        "proposed_soln": "Edge IoT traffic controller using ultrasonic sensors and overhead camera vehicle counts to calculate optimal signal phasing.",
        "methodology": "Sensor signal polling, background vehicle subtraction algorithm, micro-controller actuation, and MQTT cloud telemetry.",
        "technologies": "Arduino, Raspberry Pi, Python, OpenCV, MQTT, C++",
        "key_features": "Real-time queue length estimation, emergency vehicle preemption, traffic density analytics, solar-powered edge operation",
        "keywords": "IoT, Smart Traffic, Intelligent Transportation, Embedded Systems, Computer Vision",
        "expected_outcomes": "30% reduction in intersection delay times and 15% reduction in carbon emissions.",
    },
    {
        "title": "Online Library Management System",
        "problem_stmt": "Traditional paper book-lending workflows suffer from missing index cards, untracked overdue returns, and high administrative overhead.",
        "objectives": "Modernize college library operations with barcode scanning, self-service search, and automated fine calculation.",
        "proposed_soln": "Full-stack web application supporting catalog indexing, book reservations, student book tracking, and automated email reminders.",
        "methodology": "Database normalization, secure role-based access control, transaction isolation for book checkouts, and responsive UI design.",
        "technologies": "FastAPI, React.js, MySQL, Docker",
        "key_features": "Barcode scanning checkout, student search portal, automated late fee ledger, inventory reporting",
        "keywords": "Web Application, Library Management, CRUD Operations, Database Systems",
        "expected_outcomes": "Seamless tracking of over 10,000 library volumes with zero record discrepancies.",
    },
    {
        "title": "Fake News Detection Using NLP",
        "problem_stmt": "Viral misinformation and fabricated news stories across social platforms manipulate public opinion and create social unrest.",
        "objectives": "Identify false or deceptive claims in digital news articles using linguistic indicators and fine-tuned transformer language models.",
        "proposed_soln": "End-to-end NLP verification pipeline combining TF-IDF n-grams with a fine-tuned BERT transformer classifier.",
        "methodology": "Text normalization, stop-word removal, contextual tokenization, cross-attention fine-tuning, and probability threshold calibration.",
        "technologies": "Python, Transformers, PyTorch, HuggingFace, FastAPI",
        "key_features": "Confidence score breakdown, highlighted deceptive phrases, browser extension integration, multilingual support",
        "keywords": "Natural Language Processing, NLP, Fake News Detection, BERT, Text Classification",
        "expected_outcomes": "92% F1-score on public benchmark fake news datasets.",
    },
    {
        "title": "Mental Health Chatbot Using NLP",
        "problem_stmt": "Stigma, expensive therapy costs, and shortage of counselors prevent college students from seeking timely mental health support.",
        "objectives": "Provide 24/7 empathetic conversational mental health triage, mood tracking, and evidence-based CBT exercises.",
        "proposed_soln": "Conversational AI assistant with sentiment analysis and empathetic dialogue generation paired with emergency crisis escalation.",
        "methodology": "Intent classification with RoBERTa, emotion detection, rule-guided cognitive behavioral therapy workflows, and secure transcript encryption.",
        "technologies": "Python, RoBERTa, PyTorch, LangChain, React Native",
        "key_features": "Daily mood journal, crisis helpline auto-escalation, guided mindfulness exercises, anonymized user sessions",
        "keywords": "Conversational AI, Mental Health, NLP, Sentiment Analysis, Chatbot",
        "expected_outcomes": "Timely conversational assistance and proactive emergency referral for distressed students.",
    },
    {
        "title": "Crop Disease Detection Using CNN",
        "problem_stmt": "Foliar crop infections spread rapidly in rural farms where agricultural extension specialists are rarely available.",
        "objectives": "Enable farmers to identify plant diseases instantly from smartphone leaf photos and receive recommended treatments.",
        "proposed_soln": "Deep convolutional neural network trained on the PlantVillage dataset with edge deployment on mobile devices.",
        "methodology": "Image augmentation, transfer learning with MobileNetV3 and ResNet50, quantization for mobile latency, and offline inference.",
        "technologies": "Python, TensorFlow, Keras, Flutter, OpenCV",
        "key_features": "Instant offline diagnosis, 38 leaf disease classes supported, organic pesticide recommendations, weather alert integration",
        "keywords": "Computer Vision, Deep Learning, CNN, Agriculture, MobileNet, Crop Disease",
        "expected_outcomes": "Classification accuracy above 95% with sub-second inference on low-cost smartphones.",
    },
    {
        "title": "Resume Screening System Using Machine Learning",
        "problem_stmt": "Corporate recruiters are overwhelmed by hundreds of unformatted applicant resumes for every open position.",
        "objectives": "Rank candidate resumes objectively by matching extracted candidate skills and experiences against job requisitions.",
        "proposed_soln": "Automated resume parsing engine using spaCy NER and Sentence-BERT embedding similarity to compute semantic candidate suitability.",
        "methodology": "PDF text extraction, custom entity recognition for skills/education, dense vector cosine matching, and percentile ranking.",
        "technologies": "Python, spaCy, Sentence-BERT, Scikit-learn, Streamlit",
        "key_features": "Skill gap visualizer, unbiased blind screening mode, multi-resume batch processing, PDF report generation",
        "keywords": "Resume Screening, Named Entity Recognition, Sentence-BERT, Machine Learning, HR Tech",
        "expected_outcomes": "70% reduction in initial candidate screening time.",
    },
    {
        "title": "Water Quality Monitoring Using IoT",
        "problem_stmt": "Industrial and agricultural runoff frequently contaminates municipal water supplies without immediate notification.",
        "objectives": "Continuously monitor and transmit critical drinking water parameters to prevent public health waterborne outbreaks.",
        "proposed_soln": "Distributed sensor probe measuring pH, turbidity, dissolved oxygen, and temperature with GSM telemetry to an open municipal dashboard.",
        "methodology": "Analog sensor sampling, calibration curve interpolation, micro-controller data transmission, and anomaly threshold triggering.",
        "technologies": "ESP32, C++, ThingsBoard, Python, GSM SIM800L",
        "key_features": "Real-time water quality index (WQI), instant SMS contamination alerts, historical telemetry graphs, battery-solar backup",
        "keywords": "IoT, Water Quality, Environmental Monitoring, ESP32, Smart Sensors",
        "expected_outcomes": "Continuous 24/7 telemetry with instant alert generation when turbidity or pH exceeds potable limits.",
    },
    {
        "title": "Automated Campus Water Recycling Monitor",
        "problem_stmt": "Wastewater treatment plants in educational institutions lack automated monitoring of filtration efficiency and recycled water clarity.",
        "objectives": "Track greywater reclamation quality metrics automatically before routing to campus landscaping sprinklers.",
        "proposed_soln": "Edge optical sensors and turbidity meters integrated with an automated multi-valve routing switchboard.",
        "methodology": "Sensor fusion, threshold comparator logic, solenoid valve control, and telemetry logging to cloud database.",
        "technologies": "Arduino, Raspberry Pi, Python, MySQL, Chart.js",
        "key_features": "Turbidity safety interlock, sprinkler pump auto-shutoff, daily recycling volume analytics, maintenance alert triggers",
        "keywords": "Water Recycling, Campus Sustainability, IoT, Embedded Systems, Automation",
        "expected_outcomes": "100% prevention of contaminated water routing to public campus landscape areas.",
    },
    {
        "title": "Smart Surveillance Drone using Deep Learning",
        "problem_stmt": "Ground security personnel cannot effectively monitor large university campus perimeters and unlit construction areas at night.",
        "objectives": "Provide autonomous aerial patrol with automated intruder detection and geofence boundary alerting.",
        "proposed_soln": "Autonomous quadcopter equipped with an edge computing unit running YOLOv8 for real-time person and vehicle tracking.",
        "methodology": "Way-point mission navigation, onboard edge inference with TensorRT, object tracking with ByteTRACK, and RTSP video streaming.",
        "technologies": "Python, YOLOv8, TensorRT, ROS2, Raspberry Pi, ArduPilot",
        "key_features": "Thermal & RGB tracking, perimeter breach alerts, autonomous return-to-home on low battery, GPS target tagging",
        "keywords": "Drone, Deep Learning, YOLOv8, Computer Vision, Autonomous Systems, Security",
        "expected_outcomes": "Autonomous perimeter coverage with real-time detection of unauthorized human movement.",
    },
    {
        "title": "Decentralized Credential Verification on Blockchain",
        "problem_stmt": "Academic degree fraud and slow manual background verification processes cause significant friction in international hiring.",
        "objectives": "Issue tamper-proof cryptographic academic credentials that employers can verify instantaneously without contacting the university.",
        "proposed_soln": "Ethereum/Polygon smart contract architecture storing IPFS document hashes signed by the university's institutional private key.",
        "methodology": "ERC-721 soulbound token design, IPFS content addressing, Web3 cryptographic signature verification, and QR-code integration.",
        "technologies": "Solidity, Web3.js, Hardhat, IPFS, React, Polygon",
        "key_features": "Instant QR-code verification, soulbound non-transferable certificates, zero university verification fees, immutable revocation ledger",
        "keywords": "Blockchain, Ethereum, Smart Contracts, Decentralized Identity, IPFS, Cryptography",
        "expected_outcomes": "Instantaneous degree authenticity verification with mathematical immutability.",
    },
    {
        "title": "Autonomous Ground Rover for Precision Agriculture",
        "problem_stmt": "Manual weed removal and crop inspection require intensive manual labor in large-scale vegetable farming.",
        "objectives": "Deploy an autonomous small ground rover capable of row-following, weed identification, and targeted micro-spraying.",
        "proposed_soln": "Differential-drive robot navigating crop rows using computer vision lane guidance and precision actuator spraying.",
        "methodology": "Stereo camera visual odometry, semantic segmentation of weed vs crop foliage, PID motor speed control, and micro-nozzle spraying.",
        "technologies": "ROS2, Python, OpenCV, PyTorch, C++, Arduino",
        "key_features": "Autonomous row navigation, selective chemical micro-spraying, obstacle avoidance, battery solar-assist recharge",
        "keywords": "Robotics, Autonomous Rover, Precision Agriculture, Computer Vision, ROS2",
        "expected_outcomes": "80% reduction in chemical pesticide consumption through selective micro-spraying.",
    },
    {
        "title": "Secure Cloud Storage with End-to-End Encryption",
        "problem_stmt": "Cloud storage providers retain decryption capabilities, exposing sensitive user documents to insider leaks and server breaches.",
        "objectives": "Provide client-side zero-knowledge encrypted file storage where server administrators have zero access to plaintext contents.",
        "proposed_soln": "Web-based cloud storage utilizing client-side AES-256-GCM encryption with PBKDF2 key derivation and chunked file streaming.",
        "methodology": "Browser Web Cryptography API for client-side encryption, authenticated symmetric encryption (GCM), chunked binary uploads, and public-key sharing.",
        "technologies": "Web Crypto API, React, FastAPI, MinIO/S3, Python",
        "key_features": "Zero-knowledge architecture, client-side encryption before upload, secure time-limited file share links, integrity verification via SHA-256",
        "keywords": "Cybersecurity, End-to-End Encryption, AES-256, Cloud Storage, Zero Knowledge",
        "expected_outcomes": "Complete data confidentiality with cryptographic proof that server hosts cannot read stored user files.",
    },
]


def reset_and_seed():
    print("=" * 65)
    print("  INITIALIZING CLEAN 10-TABLE DATABASE SCHEMA & SEEDING")
    print("=" * 65)

    with engine.connect() as conn:
        print("[1/6] Disabling foreign key checks and dropping obsolete tables...")
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        
        # Drop all tables cleanly
        for tbl in [
            "email_verifications", "faculty_sections", "faculty_profiles", "users",
            "faculty_reviews", "similarity_reports", "embeddings",
            "under_review_projects", "projects", "students", "faculty", "hods",
            "sections", "departments"
        ]:
            conn.execute(text(f"DROP TABLE IF EXISTS `{tbl}`;"))
        
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        conn.commit()

    print("[2/6] Creating all 10 required tables via SQLAlchemy metadata...")
    Base.metadata.create_all(bind=engine)
    print("      -> Successfully created: departments, sections, students, faculty, hods,")
    print("         under_review_projects, projects, embeddings, similarity_reports, faculty_reviews.")

    db = SessionLocal()
    try:
        print("[3/6] Seeding Department (CSE) and Sections (CSE-A, CSE-B, CSE-C)...")
        cse_dept = Department(
            department_name="Computer Science & Engineering",
            department_code="CSE",
            description="Department of Computer Science & Engineering",
            is_active=True,
        )
        db.add(cse_dept)
        db.commit()
        db.refresh(cse_dept)

        sections = []
        for s_name in ["CSE-A", "CSE-B", "CSE-C"]:
            sec = Section(
                department_id=cse_dept.id,
                section_name=s_name,
                academic_year="2026-2027",
                semester="5",
                is_active=True,
            )
            db.add(sec)
            sections.append(sec)
        db.commit()

        print("[4/6] Seeding HOD and Faculty credentials...")
        # 1. HOD Account
        hod = HOD(
            hod_code="HOD_CSE_01",
            name="Dr. K. S. Ramanujan",
            email="hod_cse@college.edu",
            password_hash=hash_password("HodPass@123"),
            dept_id=cse_dept.id,
            is_active=True,
        )
        db.add(hod)

        # 2. Faculty Account (Department-Level Reviewer)
        fac_dept = Faculty(
            faculty_code="FAC_CSE_01",
            name="Prof. Rajesh Sharma",
            email="prof_cse@college.edu",
            password_hash=hash_password("FacultyPass@123"),
            dept_id=cse_dept.id,
            permission_level="department",
            assigned_sections="CSE-A,CSE-B,CSE-C",
            is_active=True,
        )
        db.add(fac_dept)

        # 3. Faculty Account (Section-Level Reviewer)
        fac_sec = Faculty(
            faculty_code="FAC_CSE_02",
            name="Prof. Sunita Rao",
            email="prof_sec@college.edu",
            password_hash=hash_password("FacultyPass@123"),
            dept_id=cse_dept.id,
            permission_level="section",
            assigned_sections="CSE-A,CSE-B",
            is_active=True,
        )
        db.add(fac_sec)
        db.commit()

        print("      Created HOD:     hod_cse@college.edu / HodPass@123")
        print("      Created Faculty: prof_cse@college.edu / FacultyPass@123 (Dept-level)")
        print("      Created Faculty: prof_sec@college.edu / FacultyPass@123 (Section-level)")

        print("[5/6] Preloading Sentence-BERT model (all-MiniLM-L6-v2)...")
        model = get_model()
        print("      Sentence-BERT ready.")

        print("[6/6] Seeding 15 Reference Approved Projects into `projects` table...")
        sec_names = ["CSE-A", "CSE-B", "CSE-C"]

        for idx, p_info in enumerate(REFERENCE_PROJECTS, start=1):
            usn = f"1NH23CS{idx:03d}"
            sec_name = sec_names[(idx - 1) % len(sec_names)]

            # 1. Create reference student
            ref_student = Student(
                usn=usn,
                name=f"Student {idx:02d}",
                section=sec_name,
                email=f"student{idx:02d}@college.edu",
                password_hash=hash_password("Student@123"),
                dept_id=cse_dept.id,
                project_id=None,
                academic_year="2026-2027",
                semester="5",
            )
            db.add(ref_student)
            db.commit()
            db.refresh(ref_student)

            # 2. Insert into projects table
            structured_details = {
                "title": p_info["title"],
                "problem_stmt": p_info["problem_stmt"],
                "proposed_soln": p_info["proposed_soln"],
                "objectives": p_info["objectives"],
                "key_features": p_info["key_features"],
                "methodology": p_info["methodology"],
                "technologies": p_info["technologies"],
                "expected_outcomes": p_info["expected_outcomes"],
                "keywords": p_info["keywords"],
            }
            project = Project(
                student_usn=usn,
                project_title=p_info["title"],
                project_details=json.dumps(structured_details),
                dept_id=cse_dept.id,
                approval_date=datetime.utcnow(),
                academic_year="2026-2027",
                semester="5",
                section=sec_name,
            )
            db.add(project)
            db.commit()
            db.refresh(project)

            # 3. Update student.project_id
            ref_student.project_id = project.project_id
            db.commit()

            # 4. Generate Sentence-BERT vector
            composite = build_composite_text(
                title=p_info["title"],
                problem_stmt=p_info["problem_stmt"],
                objectives=p_info["objectives"],
                proposed_soln=p_info["proposed_soln"],
                methodology=p_info["methodology"],
                technologies=p_info["technologies"],
                key_features=p_info["key_features"],
            )
            vec = generate_embedding(composite)
            emb = Embedding(
                project_id=project.project_id,
                review_project_id=None,
                vector_json=embedding_to_json(vec),
                model_used="all-MiniLM-L6-v2",
            )
            db.add(emb)
            db.commit()
            print(f"      [Seeded Project #{idx}] '{p_info['title']}' -> Student {usn} ({sec_name})")

        print("=" * 65)
        print("  CLEAN SCHEMA INITIALIZATION & SEEDING COMPLETED SUCCESSFULLY!")
        print("=" * 65)

    except Exception as e:
        db.rollback()
        print(f"\n[ERROR] Seeding failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    reset_and_seed()
