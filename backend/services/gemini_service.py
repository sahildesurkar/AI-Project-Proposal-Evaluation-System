"""
services/gemini_service.py
───────────────────────────
Optional Gemini AI integration for:
  1. Explaining WHY two project proposals are similar.
  2. Suggesting HOW the student can improve their proposal.

This module is OPTIONAL — if GEMINI_API_KEY is empty in .env,
both functions return None gracefully (no crash).

Gemini Flash is used because:
  - It is fast and inexpensive.
  - It is available on the free tier.
  - It follows instructions reliably for structured output.
"""

import google.generativeai as genai

from core.config import settings

# Configure Gemini only if key exists
_gemini_ready = False

if settings.GEMINI_API_KEY:
    try:
        genai.configure(api_key=settings.GEMINI_API_KEY)
        _gemini_ready = True
        print("[Gemini] API configured successfully.")
    except Exception as e:
        print(f"[Gemini] Configuration failed: {e}")
else:
    print("[Gemini] No API key found. LLM features disabled.")


def _call_gemini(prompt: str) -> str | None:
    """Internal helper to call Gemini and return the text response."""
    if not _gemini_ready:
        return None
    try:
        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        print(f"[Gemini] API call failed: {e}")
        return None


def explain_similarity(
    new_title: str,
    new_problem: str,
    matched_title: str,
    matched_problem: str,
    score_percent: str,
) -> str | None:
    """
    Ask Gemini to explain why two project proposals are similar.
    Returns a plain-English explanation string, or None if unavailable.
    """
    prompt = f"""
You are helping a college student understand why their project proposal is similar to an existing one.

--- New Proposal ---
Title: {new_title}
Problem Statement: {new_problem}

--- Most Similar Existing Proposal ---
Title: {matched_title}
Problem Statement: {matched_problem}

Similarity Score: {score_percent}

Your task:
1. Explain in 3-4 sentences why these two proposals are considered similar.
2. Focus on shared concepts, goals, or domain — not word-for-word matching.
3. Use simple language a college student can understand.
4. Do NOT say the student copied anything.

Write only the explanation paragraph. No headings or bullet points.
"""
    return _call_gemini(prompt)


def suggest_improvements(
    title: str,
    problem: str,
    matched_title: str,
    matched_problem: str,
) -> str | None:
    """
    Ask Gemini to suggest 3 specific ways the student can differentiate their proposal.
    Returns a formatted string with suggestions, or None if unavailable.
    """
    prompt = f"""
You are helping a college student improve their mini-project proposal so it is more unique.

--- Student's Proposal ---
Title: {title}
Problem Statement: {problem}

--- Most Similar Existing Proposal ---
Title: {matched_title}
Problem Statement: {matched_problem}

Your task:
Give exactly 3 specific, practical suggestions to make the student's proposal more unique.
Each suggestion should be one sentence and start with an action verb.
Focus on: different target users, specific technology, different domain, or narrower scope.

Format your response exactly like this:
1. [Suggestion one]
2. [Suggestion two]
3. [Suggestion three]
"""
    return _call_gemini(prompt)
