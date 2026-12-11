"""
services/pdf_service.py
───────────────────────
Handles synopsis PDF validation, clean text extraction via PyMuPDF (fitz),
OCR fallback via pytesseract, and structured extraction of the 9 required project key points:
  1. Project Title
  2. Problem Statement
  3. Proposed Solution
  4. Main Objectives
  5. Key Features
  6. Methodology
  7. Technologies Used
  8. Expected Outcome
  9. Important Keywords

Workflow:
  PDF -> Clean Text / OCR -> Structured Key Points Extraction (Gemini AI or Rule-Based NLP)
  -> Student Verification & Editing -> Database JSON storage.
"""

import io
import json
import os
import re
import time
from typing import Dict, List, Optional
import fitz  # PyMuPDF
from PIL import Image

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False

from fastapi import HTTPException, UploadFile, status
from core.config import settings
from schemas import ExtractedSynopsis
from services import gemini_service

MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024  # 15 MB limit


def ensure_upload_dir() -> str:
    """Ensure the uploads directory exists and return absolute path."""
    upload_path = os.path.abspath(settings.UPLOAD_DIR)
    os.makedirs(upload_path, exist_ok=True)
    return upload_path


def validate_pdf_file(file: UploadFile, content: bytes) -> None:
    """
    Validates file extension, magic bytes, file size, and password protection.
    """
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file type. Only PDF files (.pdf) are allowed.",
        )

    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File exceeds the maximum allowed size of {MAX_FILE_SIZE_BYTES // (1024*1024)} MB.",
        )

    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is not a valid PDF document or is corrupted.",
        )

    try:
        doc = fitz.open(stream=content, filetype="pdf")
        if doc.is_encrypted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Password-protected PDFs are not supported. Please remove the password and try again.",
            )
        if len(doc) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded PDF contains no pages.",
            )
        doc.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Corrupted or unreadable PDF: {str(e)}",
        )


def clean_pdf_text(text: str) -> str:
    """
    Cleans unnecessary whitespace, page numbers, headers/footers, and formatting noise.
    """
    # Remove page numbers like "Page 1 of 5", "1 / 4", "Page 2"
    cleaned = re.sub(r"(?i)\bpage\s*\d+\s*(?:of|\/)\s*\d+\b", "", text)
    cleaned = re.sub(r"(?i)\bpage\s*\d+\b", "", cleaned)
    
    # Remove common headers/footers
    cleaned = re.sub(r"(?i)department\s+of\s+computer\s+science.*?semester", "", cleaned)

    # Normalize multiple newlines and spaces
    lines = [line.strip() for line in cleaned.split("\n")]
    # Remove isolated bullet symbols or lone characters
    lines = [l for l in lines if l and l not in ("•", "–", "-", "*", "|")]
    return "\n".join(lines).strip()


def extract_text_from_pdf(content: bytes) -> str:
    """
    Extracts text using PyMuPDF. If minimal text is extracted (< 40 words)
    and pytesseract is available, performs OCR on rendered page images.
    """
    doc = fitz.open(stream=content, filetype="pdf")
    full_text_parts = []

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        if text and text.strip():
            full_text_parts.append(text.strip())

    extracted_text = "\n\n".join(full_text_parts).strip()
    extracted_text = clean_pdf_text(extracted_text)

    # OCR Fallback if page contains very little text (e.g. scanned image)
    word_count = len(extracted_text.split())
    if word_count < 40 and PYTESSERACT_AVAILABLE:
        print(f"[PDF] Low word count ({word_count}). Triggering Tesseract OCR fallback...")
        ocr_parts = []
        for page_num in range(min(len(doc), 5)):
            page = doc[page_num]
            pix = page.get_pixmap(dpi=150)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            try:
                ocr_text = pytesseract.image_to_string(img)
                if ocr_text.strip():
                    ocr_parts.append(ocr_text.strip())
            except Exception as ocr_err:
                print(f"[PDF] OCR failed for page {page_num}: {ocr_err}")

        if ocr_parts:
            extracted_text = clean_pdf_text("\n\n".join(ocr_parts).strip())

    doc.close()

    if not extracted_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Could not extract readable text from the document. Please ensure the PDF has selectable text or valid scans.",
        )

    return extracted_text


def extract_structured_with_llm(raw_text: str) -> Optional[Dict[str, str]]:
    """
    Uses Gemini LLM to accurately extract the 9 required structured key points.
    Returns None if LLM is unavailable or fails.
    """
    if not gemini_service._gemini_ready:
        return None

    prompt = f"""
You are an expert academic project evaluator. Analyze the following college project synopsis text and extract the 9 required structured sections.

SYNOPISIS TEXT:
\"\"\"
{raw_text[:4000]}
\"\"\"

Return ONLY a valid JSON object with the following exact keys:
{{
  "title": "Exact or inferred Project Title",
  "problem_stmt": "Clear description of the problem statement and its significance",
  "proposed_soln": "Description of the proposed solution and core approach",
  "objectives": "List of specific project goals and main objectives",
  "key_features": "Core functional features and capabilities",
  "methodology": "System architecture, workflow, and implementation method",
  "technologies": "Tools, libraries, programming languages, databases, or frameworks used",
  "expected_outcomes": "Measurable expected deliverables and outcomes",
  "keywords": "Comma-separated list of 5-10 core domain and technical keywords"
}}

IMPORTANT RULES:
- Do not invent or hallucinate information. If any section is not mentioned in the synopsis text, set its value to "Not specified in synopsis".
- Ensure the values are well-written, informative, and complete without random truncations.
- Return ONLY the raw JSON string. Do not wrap in markdown quotes.
"""
    try:
        response_text = gemini_service._call_gemini(prompt)
        if not response_text:
            return None
        # Clean potential markdown fences
        cleaned = re.sub(r"^```(?:json)?\s*", "", response_text, flags=re.MULTILINE)
        cleaned = re.sub(r"\s*```$", "", cleaned, flags=re.MULTILINE).strip()
        data = json.loads(cleaned)
        
        # Validate that all 9 keys exist
        required_keys = ["title", "problem_stmt", "proposed_soln", "objectives", "key_features", "methodology", "technologies", "expected_outcomes", "keywords"]
        for k in required_keys:
            if k not in data or not data[k] or str(data[k]).strip() == "":
                data[k] = "Not specified in synopsis"
        return data
    except Exception as e:
        print(f"[PDF] LLM extraction failed: {e}. Falling back to rule-based NLP extraction.")
        return None


def extract_structured_rule_based(text: str) -> Dict[str, str]:
    """
    Comprehensive rule-based section parser with regex header detection,
    keyword extraction, and heuristic fallbacks.
    Marks missing sections as 'Not specified in synopsis' instead of inventing data.
    """
    lines = [l.strip() for l in text.split("\n") if l.strip()]

    section_patterns = {
        "title": [
            r"^(?:project\s+)?title\s*[:\-]\s*(.*)",
            r"^(?:mini\s+project\s+title)\s*[:\-]?\s*(.*)",
        ],
        "problem_stmt": [
            r"^problem\s+statement\s*[:\-]?(.*)",
            r"^problem\s+definition\s*[:\-]?(.*)",
            r"^problem\s*[:\-]?(.*)",
        ],
        "proposed_soln": [
            r"^proposed\s+solution\s*[:\-]?(.*)",
            r"^proposed\s+system\s*[:\-]?(.*)",
            r"^solution\s*[:\-]?(.*)",
        ],
        "objectives": [
            r"^objectives?\s*[:\-]?(.*)",
            r"^project\s+objectives?\s*[:\-]?(.*)",
            r"^goals?\s*[:\-]?(.*)",
        ],
        "key_features": [
            r"^key\s+features?\s*[:\-]?(.*)",
            r"^features?\s*[:\-]?(.*)",
            r"^functional\s+requirements?\s*[:\-]?(.*)",
        ],
        "methodology": [
            r"^methodology\s*[:\-]?(.*)",
            r"^system\s+architecture\s*[:\-]?(.*)",
            r"^implementation\s+details?\s*[:\-]?(.*)",
            r"^approach\s*[:\-]?(.*)",
        ],
        "technologies": [
            r"^technologies\s*(?:used)?\s*[:\-]?(.*)",
            r"^tools\s*(?:and|&)\s*technologies\s*[:\-]?(.*)",
            r"^tech\s+stack\s*[:\-]?(.*)",
            r"^software\s+requirements?\s*[:\-]?(.*)",
        ],
        "expected_outcomes": [
            r"^expected\s+outcomes?\s*[:\-]?(.*)",
            r"^expected\s+results?\s*[:\-]?(.*)",
            r"^outcomes?\s*[:\-]?(.*)",
            r"^deliverables?\s*[:\-]?(.*)",
        ],
    }

    headings_map = []
    for idx, line in enumerate(lines):
        line_clean = line.lower()
        matched_section = None
        inline_val = ""

        for s_key, patterns in section_patterns.items():
            for p in patterns:
                m = re.match(p, line_clean, re.IGNORECASE)
                if m:
                    matched_section = s_key
                    inline_val = line[m.start(1):].strip() if m.groups() else ""
                    break
            if matched_section:
                break

        if matched_section:
            headings_map.append((idx, matched_section, inline_val))

    extracted = {
        "title": "",
        "problem_stmt": "",
        "proposed_soln": "",
        "objectives": "",
        "key_features": "",
        "methodology": "",
        "technologies": "",
        "expected_outcomes": "",
        "keywords": "",
    }

    if headings_map:
        for i, (line_idx, s_key, inline_val) in enumerate(headings_map):
            next_line_idx = headings_map[i + 1][0] if i + 1 < len(headings_map) else len(lines)
            content_lines = []
            if inline_val:
                content_lines.append(inline_val)
            for l in lines[line_idx + 1 : next_line_idx]:
                content_lines.append(l)
            extracted[s_key] = "\n".join(content_lines).strip()

    # Title fallback: First prominent line
    if not extracted["title"] and lines:
        for l in lines[:6]:
            if len(l.split()) >= 3 and not any(k in l.lower() for k in ["university", "department", "college", "synopsis"]):
                extracted["title"] = l
                break

    # Problem Statement fallback
    if not extracted["problem_stmt"] and len(lines) > 2:
        extracted["problem_stmt"] = "\n".join(lines[1:min(len(lines), 8)])

    # Extract important technical keywords
    known_tech = [
        "python", "react", "fastapi", "machine learning", "deep learning", "nlp", "cnn",
        "sentence transformers", "bert", "opencv", "computer vision", "iot", "arduino",
        "raspberry pi", "blockchain", "node.js", "docker", "flutter", "kotlin", "tensorflow",
        "pytorch", "scikit-learn", "xgboost", "random forest", "mongodb", "mysql", "aws"
    ]
    full_lower = text.lower()
    found_keywords = [t.title() for t in known_tech if t in full_lower]
    extracted["keywords"] = ", ".join(found_keywords) if found_keywords else "Computer Science, Software Engineering"

    # Mark any missing section cleanly as "Not specified in synopsis"
    for k, v in extracted.items():
        if not v or v.strip() == "":
            extracted[k] = "Not specified in synopsis"

    return extracted


async def process_synopsis_pdf(file: UploadFile) -> ExtractedSynopsis:
    """
    Full Synopsis Ingestion Pipeline:
    1. Read and validate uploaded PDF file.
    2. Save securely to disk.
    3. Extract text (PyMuPDF with OCR fallback).
    4. AI-based structured information extraction (Gemini LLM with NLP rule-based fallback).
    5. Returns ExtractedSynopsis schema with all 9 structured key points.
    """
    content = await file.read()
    validate_pdf_file(file, content)

    upload_dir = ensure_upload_dir()
    clean_filename = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", file.filename)
    unique_filename = f"{int(time.time())}_{clean_filename}"
    file_path = os.path.join(upload_dir, unique_filename)

    with open(file_path, "wb") as f:
        f.write(content)

    raw_text = extract_text_from_pdf(content)

    # Step 1: Try AI-based structured extraction via Gemini
    sections = extract_structured_with_llm(raw_text)

    # Step 2: Fallback to rule-based parser if LLM unavailable
    if not sections:
        sections = extract_structured_rule_based(raw_text)

    rel_path = os.path.join(settings.UPLOAD_DIR, unique_filename).replace("\\", "/")

    return ExtractedSynopsis(
        title=sections.get("title", "Untitled Project"),
        problem_stmt=sections.get("problem_stmt", "Not specified in synopsis"),
        proposed_soln=sections.get("proposed_soln", "Not specified in synopsis"),
        objectives=sections.get("objectives", "Not specified in synopsis"),
        key_features=sections.get("key_features", "Not specified in synopsis"),
        methodology=sections.get("methodology", "Not specified in synopsis"),
        technologies=sections.get("technologies", "Not specified in synopsis"),
        domain=sections.get("keywords", "General Computer Science"),
        expected_outcomes=sections.get("expected_outcomes", "Not specified in synopsis"),
        raw_text=raw_text[:2000],
        file_path=rel_path,
        total_words=len(raw_text.split()),
    )
