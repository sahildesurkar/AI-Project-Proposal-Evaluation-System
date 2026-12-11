"""
seed_dataset.py
────────────────
Run this script ONCE after setting up the database to seed
it with ~20 sample project proposals.

These are used as the initial "reference database" so the
similarity checker has something to compare against.

Usage:
  cd backend
  python seed_dataset.py

After running, you will see the embeddings generated and stored.
"""

import json
import sys
import os

# Add backend folder to path
sys.path.insert(0, os.path.dirname(__file__))

from database import Base, SessionLocal, engine
from models import Embedding, Submission, User
from services.nlp_service import (
    build_combined_text, embedding_to_json, generate_embedding, load_model
)
from core.security import hash_password

# ── Sample project proposals ──────────────────────────────────────
SAMPLE_PROJECTS = [
    {
        "title": "AI-Based Disease Prediction System",
        "problem": "Patients in rural areas lack access to medical diagnosis. Doctors are unavailable or overloaded. This project builds an ML-based disease prediction system using symptoms entered by the user.",
        "objectives": "1. Collect symptom-disease dataset. 2. Train classification model. 3. Build web interface. 4. Provide prediction with confidence score.",
        "solution": "Use Random Forest or Naive Bayes classifier trained on a medical symptom dataset. Deploy as a Flask web app.",
    },
    {
        "title": "Student Attendance Management Using Face Recognition",
        "problem": "Manual attendance recording in classrooms is time-consuming and error-prone. Faculty spend significant time marking attendance instead of teaching.",
        "objectives": "1. Capture classroom images. 2. Detect and recognize faces. 3. Mark attendance automatically. 4. Generate reports.",
        "solution": "Use OpenCV and face_recognition library to identify students. Store attendance in MySQL.",
    },
    {
        "title": "E-Commerce Platform for Local Farmers",
        "problem": "Small-scale farmers cannot directly sell their produce to consumers. They depend on middlemen who take large commissions, reducing farmer income.",
        "objectives": "1. Create marketplace for farmers. 2. Enable direct buyer-seller interaction. 3. Provide payment gateway integration. 4. Manage product listings.",
        "solution": "Build a React frontend with Node.js backend. Integrate Razorpay for payments.",
    },
    {
        "title": "Smart Traffic Light Control System Using IoT",
        "problem": "Fixed-timer traffic lights cause unnecessary waiting even when roads are empty. This wastes fuel and increases pollution.",
        "objectives": "1. Detect vehicle count at intersections. 2. Dynamically adjust signal timing. 3. Reduce average waiting time.",
        "solution": "Use IoT sensors and camera-based vehicle detection. Control signals via Arduino/Raspberry Pi.",
    },
    {
        "title": "Online Library Management System",
        "problem": "College libraries still rely on manual book-issue and return processes. Students waste time standing in queues and librarians manually track records.",
        "objectives": "1. Digitize book catalogue. 2. Online book issue and return. 3. Send due-date reminders. 4. Generate fine reports.",
        "solution": "PHP with MySQL backend. Bootstrap frontend. Email notification via SMTP.",
    },
    {
        "title": "Fake News Detection Using NLP",
        "problem": "Misinformation spreads rapidly on social media. Users cannot distinguish reliable news from fabricated stories.",
        "objectives": "1. Collect labeled news dataset. 2. Preprocess text. 3. Train binary classifier. 4. Provide browser extension for real-time detection.",
        "solution": "Use TF-IDF or BERT embeddings with Logistic Regression / LSTM classifier.",
    },
    {
        "title": "Mental Health Chatbot Using NLP",
        "problem": "Students and young adults face mental health challenges but hesitate to seek professional help due to stigma or cost.",
        "objectives": "1. Build conversational chatbot. 2. Provide empathetic responses. 3. Recommend professional help when needed.",
        "solution": "Use Rasa or Dialogflow. Fine-tune a small language model on mental health conversations.",
    },
    {
        "title": "Crop Disease Detection Using CNN",
        "problem": "Farmers lose significant crop yield due to undetected plant diseases. Early detection through images can prevent widespread crop loss.",
        "objectives": "1. Collect plant disease image dataset. 2. Train CNN model. 3. Build mobile-friendly interface. 4. Provide treatment recommendations.",
        "solution": "Use MobileNet or VGG16 pre-trained model fine-tuned on PlantVillage dataset.",
    },
    {
        "title": "Resume Screening System Using Machine Learning",
        "problem": "HR teams manually review hundreds of resumes for each job posting, which is time-consuming and inconsistent.",
        "objectives": "1. Parse resume text. 2. Extract skills and experience. 3. Match with job description. 4. Rank candidates.",
        "solution": "Use NLP (spaCy) for entity extraction. Cosine similarity for matching resumes to job descriptions.",
    },
    {
        "title": "Water Quality Monitoring Using IoT",
        "problem": "Contaminated water sources in rural areas cause disease outbreaks. There is no real-time monitoring system to detect water quality issues early.",
        "objectives": "1. Install IoT sensors for pH, turbidity, and temperature. 2. Send data to cloud. 3. Alert authorities on anomaly detection.",
        "solution": "Arduino sensors + ESP8266 Wi-Fi module. Data stored in Firebase. Alert via SMS using Twilio.",
    },
    {
        "title": "Expense Tracker Application",
        "problem": "College students find it difficult to manage monthly budgets. They overspend without awareness and lack tools suited for student income levels.",
        "objectives": "1. Record daily expenses. 2. Categorize spending. 3. Set budget limits. 4. Show monthly analytics.",
        "solution": "React Native mobile app. SQLite local storage. Charts using Victory Native.",
    },
    {
        "title": "Vehicle Parking Management System",
        "problem": "Urban areas face severe parking congestion. Drivers waste fuel and time searching for available parking spots.",
        "objectives": "1. Display real-time parking slot availability. 2. Allow online slot booking. 3. Automate payment.",
        "solution": "IoT sensors in each slot. Mobile app to view and book. Payment via UPI integration.",
    },
    {
        "title": "Food Ordering System for College Canteen",
        "problem": "College canteen queues during lunch hours are long. Students waste break time waiting to order and collect food.",
        "objectives": "1. Online menu browsing. 2. Pre-order food. 3. Notify when ready. 4. Track order status.",
        "solution": "React frontend. FastAPI backend. Push notifications via Firebase.",
    },
    {
        "title": "Handwritten Text Recognition Using Deep Learning",
        "problem": "Digitizing handwritten documents is a manual and slow process. Organizations need automated tools to convert handwritten content to digital text.",
        "objectives": "1. Collect handwriting samples. 2. Preprocess images. 3. Train CNN+LSTM model. 4. Output digital text.",
        "solution": "Use CRNN (Convolutional Recurrent Neural Network) architecture. Train on IAM Handwriting Dataset.",
    },
    {
        "title": "Blood Bank Management System",
        "problem": "Blood shortages in hospitals often occur because there is no centralized platform connecting donors with recipients in real time.",
        "objectives": "1. Register donors. 2. Search blood group availability. 3. Connect donors with hospitals. 4. Send emergency alerts.",
        "solution": "Django web application. MySQL database. SMS alerts using Twilio.",
    },
    {
        "title": "AI-Powered Personal Finance Advisor",
        "problem": "Most people lack financial literacy and make poor investment decisions. A personalized AI advisor can provide tailored financial guidance.",
        "objectives": "1. Analyse income and expenses. 2. Recommend savings strategies. 3. Suggest investment options. 4. Track financial goals.",
        "solution": "GPT-based chatbot for advice. Python backend with pandas for financial analysis.",
    },
    {
        "title": "Plagiarism Detection System for Academic Papers",
        "problem": "Academic institutions need tools to detect copied content in student assignments and research papers submitted for evaluation.",
        "objectives": "1. Accept document upload. 2. Extract and compare text. 3. Calculate similarity score. 4. Highlight similar sections.",
        "solution": "Use TF-IDF and cosine similarity. Compare against stored document database.",
    },
    {
        "title": "Event Management Platform for College Festivals",
        "problem": "College cultural and technical fests are managed through manual registration, paper notices, and scattered communication channels.",
        "objectives": "1. Online event registration. 2. Schedule display. 3. Result announcements. 4. Volunteer management.",
        "solution": "MERN stack web application. Email confirmation via SendGrid.",
    },
    {
        "title": "Sign Language Recognition Using Computer Vision",
        "problem": "Communication between hearing-impaired individuals and others is a significant challenge in everyday environments.",
        "objectives": "1. Capture hand gestures via webcam. 2. Recognize ASL signs in real time. 3. Convert to text and speech.",
        "solution": "MediaPipe for hand landmark detection. Random Forest classifier for gesture mapping.",
    },
    {
        "title": "Smart Home Automation Using Voice Commands",
        "problem": "Elderly and physically disabled individuals struggle to control home appliances manually. Voice-controlled automation can improve independence.",
        "objectives": "1. Connect appliances to microcontroller. 2. Process voice commands. 3. Control devices remotely.",
        "solution": "Raspberry Pi + relay module. Google Speech API for voice recognition. MQTT protocol for device communication.",
    },
]


def seed():
    # Create tables
    Base.metadata.create_all(bind=engine)

    # Load NLP model
    load_model()

    db = SessionLocal()
    try:
        # Create a system/seed user if not exists
        seed_user = db.query(User).filter(User.email == "seed@system.local").first()
        if not seed_user:
            seed_user = User(
                name="System Seed",
                email="seed@system.local",
                password=hash_password("seed_password"),
                role="admin",
            )
            db.add(seed_user)
            db.commit()
            db.refresh(seed_user)
            print(f"[Seed] Created seed user (id={seed_user.id})")

        count_added = 0
        for project in SAMPLE_PROJECTS:
            # Check if already seeded (by title)
            exists = db.query(Submission).filter(
                Submission.title == project["title"],
                Submission.user_id == seed_user.id,
            ).first()

            if exists:
                print(f"[Seed] Already exists: {project['title'][:50]}")
                continue

            # Create submission
            sub = Submission(
                user_id=seed_user.id,
                title=project["title"],
                problem_stmt=project["problem"],
                objectives=project["objectives"],
                proposed_soln=project["solution"],
                status="approved",   # Pre-approved so they appear in comparisons
            )
            db.add(sub)
            db.commit()
            db.refresh(sub)

            # Generate and store embedding
            combined = build_combined_text(
                title=project["title"],
                problem_stmt=project["problem"],
                objectives=project["objectives"],
                proposed_soln=project["solution"],
            )
            embedding = generate_embedding(combined)

            emb = Embedding(
                submission_id=sub.id,
                vector_json=embedding_to_json(embedding),
            )
            db.add(emb)
            db.commit()

            count_added += 1
            print(f"[Seed] ✓ Added: {project['title'][:60]}")

        print(f"\n[Seed] Done! Added {count_added} new projects.")
        print("You can now test similarity checking against these proposals.")

    finally:
        db.close()


if __name__ == "__main__":
    seed()
