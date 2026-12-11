"""
services/nlp_service.py
────────────────────────
Core AI service — text preprocessing, multi-field embeddings, and vector operations.
Loads all-MiniLM-L6-v2 once on server startup.
Filters out placeholder/boilerplate text ("Not specified in synopsis") to prevent
misleading 100% false-positive matches on missing sections.
"""

import json
import re
from typing import Dict, Optional, Set

import numpy as np
from sentence_transformers import SentenceTransformer

from core.config import settings

# ── Global model instance (loaded once at startup) ────────────────
_model: SentenceTransformer | None = None

# Known placeholder / default strings produced when information is absent
PLACEHOLDER_STRINGS: Set[str] = {
    "not specified in synopsis",
    "not specified",
    "not provided",
    "not mentioned",
    "n/a",
    "na",
    "none",
    "nil",
    "null",
    "undefined",
    "tbd",
    "to be decided",
    "unknown",
    "general computer science",
    "not applicable",
}


def load_model() -> None:
    """
    Load the Sentence Transformer model into memory.
    Call this once inside the FastAPI lifespan (startup) event.
    """
    global _model
    if _model is not None:
        return
    print(f"[NLP] Loading model: {settings.EMBEDDING_MODEL} ...")
    _model = SentenceTransformer(settings.EMBEDDING_MODEL)
    print("[NLP] Model loaded successfully.")


def get_model() -> SentenceTransformer:
    """Return the loaded model, raising an error if not yet loaded."""
    if _model is None:
        load_model()
    return _model


# ── Text preprocessing & Meaningful Content Validation ────────────

def is_meaningful_content(text: Optional[str]) -> bool:
    """
    Returns True if the text contains genuine, descriptive project content.
    Returns False if the text is empty, a placeholder string, or too short
    to convey distinct technical semantics.
    """
    if not text or not isinstance(text, str):
        return False
    cleaned = text.strip().lower()
    if cleaned in PLACEHOLDER_STRINGS:
        return False
    if "not specified" in cleaned or "not provided" in cleaned:
        return False
    words = cleaned.split()
    if len(words) < 2:
        return False
    return True


def clean_text(text: Optional[str]) -> str:
    """
    Basic text cleaning:
      - Convert to lowercase
      - Remove URLs, email addresses
      - Remove special characters (keep letters, numbers, spaces)
      - Collapse multiple spaces into one
      - Strip leading/trailing whitespace
    """
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"http\S+|www\S+", "", text)
    text = re.sub(r"\S+@\S+", "", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def build_composite_text(
    title: str,
    problem_stmt: str,
    objectives: str = "",
    proposed_soln: str = "",
    methodology: str = "",
    technologies: str = "",
    key_features: str = "",
    expected_outcomes: str = "",
) -> str:
    """
    Combines only genuine, meaningful synopsis fields into a rich string
    for overall vector representation. Completely ignores placeholder strings
    like 'Not specified in synopsis' so missing fields do not pollute vectors.
    """
    parts = []

    if is_meaningful_content(title):
        parts.append(f"title: {title.strip()}")

    if is_meaningful_content(problem_stmt):
        # Problem statement is foundational: emphasize domain & problem
        parts.append(f"problem statement: {problem_stmt.strip()}")
        parts.append(f"problem statement: {problem_stmt.strip()}")

    if is_meaningful_content(proposed_soln):
        parts.append(f"proposed solution: {proposed_soln.strip()}")

    if is_meaningful_content(objectives):
        parts.append(f"objectives: {objectives.strip()}")

    if is_meaningful_content(key_features):
        parts.append(f"key features: {key_features.strip()}")

    if is_meaningful_content(methodology):
        parts.append(f"methodology: {methodology.strip()}")

    if is_meaningful_content(expected_outcomes):
        parts.append(f"expected outcomes: {expected_outcomes.strip()}")

    if is_meaningful_content(technologies):
        parts.append(f"technologies: {technologies.strip()}")

    raw_joined = " ".join(parts)
    cleaned = clean_text(raw_joined)
    return cleaned if cleaned else "unspecified academic project proposal"


# ── Embedding generation ──────────────────────────────────────────

def generate_embedding(text: str) -> np.ndarray:
    """
    Convert text into a 384-dimensional normalized float32 vector.
    """
    cleaned = clean_text(text)
    if not cleaned:
        cleaned = "unspecified project"
    model = get_model()
    embedding = model.encode(cleaned, normalize_embeddings=True)
    return embedding.astype(np.float32)


def generate_field_embeddings(fields: Dict[str, str]) -> Dict[str, Optional[np.ndarray]]:
    """
    Generates normalized embeddings for individual fields.
    Crucially: placeholder or missing fields return None so they are NEVER
    assigned false-positive 100% similarity matches.
    """
    model = get_model()
    embeddings = {}
    for key, text in fields.items():
        if is_meaningful_content(text):
            cleaned = clean_text(text)
            embeddings[key] = model.encode(cleaned, normalize_embeddings=True).astype(np.float32)
        else:
            embeddings[key] = None
    return embeddings


def cosine_similarity(v1: Optional[np.ndarray], v2: Optional[np.ndarray]) -> float:
    """Computes cosine similarity between two normalized 1D vectors."""
    if v1 is None or v2 is None:
        return 0.0
    val = float(np.dot(v1, v2))
    return max(0.0, min(1.0, val))


def embedding_to_json(embedding: np.ndarray) -> str:
    """Serialize a numpy array to a JSON string for MySQL storage."""
    return json.dumps(embedding.tolist())


def json_to_embedding(json_str: str) -> np.ndarray:
    """Deserialize a JSON string back to a numpy float32 array."""
    return np.array(json.loads(json_str), dtype=np.float32)
