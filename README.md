# AI-Powered Project Proposal Evaluation & Similarity Detection System

An end-to-end academic project management and semantic similarity detection platform featuring dedicated portals for **Students**, **Faculty**, and **HODs**. It uses **Sentence-BERT** embeddings (`all-MiniLM-L6-v2`), **FAISS** vector search, multi-section weighted scoring, and optional **Google Gemini** analysis to evaluate uploaded project synopses against approved and active departmental proposals.

---

## Key Features

- **Role-Based Portals**: Independent authentication and dashboards for Students, Faculty, and Head of Department (HOD).
- **Email OTP Verification**: In-memory SHA-256 hashed OTP flow with rate limiting, SMTP email delivery, and automatic console fallback for local development.
- **PDF Synopsis Parsing**: Extracts structured proposal fields (title, problem statement, proposed solution, objectives, key features, methodology, expected outcomes, technologies) from uploaded PDF files.
- **Semantic Similarity Engine**:
  - Department-isolated comparison against approved projects (`projects`) and active pending proposals (`under_review_projects`).
  - Weighted multi-section scoring (Problem Statement 25%, Proposed Solution 25%, Objectives 15%, Key Features 15%, Methodology 10%, Expected Outcomes 5%, Title 5%).
  - Guards against placeholder text false positives and insufficient-data submissions.
  - Configurable AI rejection threshold (default `60.0%`).
- **FIFO Faculty Review Queue**: Automatically routes proposals below the rejection threshold to faculty reviewers based on department/section permissions.
- **Optional Gemini AI Insights**: Generates natural-language similarity explanations and improvement suggestions when `GEMINI_API_KEY` is configured.

---

## Tech Stack

- **Backend**: FastAPI, SQLAlchemy, PyMySQL, MySQL, Pydantic Settings, Python-JOSE (JWT), Passlib (bcrypt)
- **AI / NLP**: `sentence-transformers` (`all-MiniLM-L6-v2`), `faiss-cpu`, `scikit-learn`, `numpy`, `google-generativeai`
- **Frontend**: React 19, Vite, React Router, Axios, Lucide React, Recharts, React Hot Toast

---

## Project Structure

```text
Similarity Detection System/
├── backend/
│   ├── core/               # Configuration, JWT security, role dependencies
│   ├── routers/            # auth, submissions, similarity, faculty, hod, admin
│   ├── services/           # nlp, similarity, pdf, gemini, email OTP services
│   ├── main.py             # FastAPI entry point & startup lifespan
│   ├── models.py           # SQLAlchemy ORM models (10-table schema)
│   ├── schemas.py          # Pydantic request/response schemas
│   ├── database.py         # MySQL engine & session setup
│   ├── database_reset_and_seed.py  # Fresh schema + sample reference projects
│   ├── requirements.txt    # Python dependencies
│   └── .env.example        # Environment variable template
├── frontend/
│   ├── src/
│   │   ├── api/            # Axios client configuration
│   │   ├── components/     # Navbar, ProtectedRoute, SimilarityResultCard
│   │   ├── context/        # AuthContext
│   │   └── pages/          # PortalSelector, Register, Student/Faculty/HOD/Admin pages
│   ├── package.json
│   └── vite.config.js
├── .gitignore
├── LICENSE
└── README.md
```

---

## Prerequisites

- **Python** 3.10+
- **Node.js** 18+ and `npm`
- **MySQL** 8.0+

---

## Getting Started

### 1. Create the MySQL Database

```sql
CREATE DATABASE similarity_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 2. Backend Setup

```bash
cd backend

# Create and activate a virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
```

Edit `backend/.env` and update at least `DATABASE_URL` and `SECRET_KEY` (generate one with `python -c "import secrets; print(secrets.token_hex(32))"`).

#### (Optional) Seed Sample Reference Projects & Accounts

```bash
python database_reset_and_seed.py
```

> **Note:** Running `uvicorn` automatically ensures all tables exist and seeds a default `CSE` department, HOD, and Faculty account if missing.

#### Start the Backend Server

```bash
uvicorn main:app --reload --port 8000
```

API documentation will be available at `http://127.0.0.1:8000/docs`.

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open the application in your browser at `http://localhost:5173`.

---

## Default Demo Accounts (Development Only)

When seeded on a fresh database, the following accounts are available:

| Role | Email | Password |
| :--- | :--- | :--- |
| **HOD** | `hod_cse@college.edu` | `HodPass@123` |
| **Faculty** | `prof_cse@college.edu` | `FacultyPass@123` |

> **Security Reminder:** Change or remove default seeded passwords before deploying to a shared or production environment.

---

## Running Tests

From the `backend/` directory (with the virtual environment activated):

```bash
python test_system.py
python test_similarity_suite.py
```

---

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
