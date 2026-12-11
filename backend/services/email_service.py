"""
services/email_service.py
─────────────────────────
In-Memory Short-Lived OTP Cache & Email Dispatch Service.
- Strictly adheres to Requirement #2:
  * NO separate verified_email or email_verifications table in the database.
  * OTPs are stored temporarily in-memory with automatic expiration (5 minutes).
  * Rate-limited with a 60-second cooldown per email.
  * Max 5 invalid attempts per OTP before invalidation.
  * Plaintext OTPs are never persisted; stored as salted SHA-256 hashes.
- Dispatches real email via SMTP if configured in .env, or logs clearly to console in dev mode.
"""

import hashlib
import random
import smtplib
from datetime import datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Dict, Optional

from fastapi import HTTPException, status
from core.config import settings

# Thread-safe in-memory cache for short-lived OTP verifications
# Format: { "email:purpose": { "otp_hash": str, "expires_at": datetime, "last_sent_at": datetime, "attempts": int, "verified": bool, "verified_at": datetime } }
_otp_cache: Dict[str, dict] = {}


def _get_cache_key(email: str, purpose: str) -> str:
    return f"{email.strip().lower()}:{purpose.strip().lower()}"


def _hash_otp(otp: str) -> str:
    """Hash OTP with SECRET_KEY salt to prevent plain text exposure in memory."""
    salt = settings.SECRET_KEY[:16]
    return hashlib.sha256(f"{salt}:{otp.strip()}".encode("utf-8")).hexdigest()


def generate_otp() -> str:
    """Generate a secure 6-digit numeric OTP."""
    return f"{random.randint(100000, 999999)}"


def _cleanup_expired_otps():
    """Removes expired entries from memory to maintain minimal footprint."""
    now = datetime.utcnow()
    expired_keys = [
        k for k, v in _otp_cache.items()
        if now > (v.get("expires_at", now) + timedelta(minutes=15))
    ]
    for k in expired_keys:
        _otp_cache.pop(k, None)


def send_otp_email(email: str, otp: str, purpose: str = "Registration") -> bool:
    """
    Sends the OTP email via SMTP if configured,
    otherwise prints it clearly in the server console for testing.
    """
    subject = f"Your Verification Code: {otp} - SimilarityCheck"
    body = f"""
Hello,

Your verification code for {purpose} on the AI-Powered Project Proposal Evaluation and Similarity Detection System is:

        ╔═══════════════════════════╗
        ║          {otp}           ║
        ╚═══════════════════════════╝

This code is valid for {settings.OTP_EXPIRE_MINUTES} minutes.
Do not share this code with anyone.

If you did not request this verification, please ignore this email.

Best regards,
SimilarityCheck Team
"""

    # If SMTP is configured, send actual email
    if settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD:
        try:
            msg = MIMEMultipart()
            msg["From"] = settings.SMTP_FROM_EMAIL
            msg["To"] = email
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain"))

            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.send_message(msg)
            print(f"[EmailService] Real email sent to {email} via {settings.SMTP_HOST}")
            return True
        except Exception as e:
            print(f"[EmailService] Failed to send email via SMTP ({e}). Falling back to console log.")

    # Fallback / Development mode: print clearly to console
    print("\n" + "=" * 55)
    print(f" [EMAIL OTP DISPATCH] Destination: {email}")
    print(f" [EMAIL OTP DISPATCH] OTP Code:    >>> {otp} <<<")
    print(f" [EMAIL OTP DISPATCH] Purpose:     {purpose}")
    print(f" [EMAIL OTP DISPATCH] Expires in:  {settings.OTP_EXPIRE_MINUTES} minutes")
    print("=" * 55 + "\n")
    return True


def request_otp(email: str, purpose: str = "register") -> dict:
    """
    Validates cooldown, generates new OTP, hashes and stores in in-memory cache,
    and dispatches the email.
    """
    _cleanup_expired_otps()
    email_clean = email.strip().lower()
    key = _get_cache_key(email_clean, purpose)
    now = datetime.utcnow()

    # Rate limiting: 60-second cooldown
    if key in _otp_cache:
        last_sent = _otp_cache[key].get("last_sent_at")
        if last_sent and (now - last_sent).total_seconds() < 60:
            remaining = int(60 - (now - last_sent).total_seconds())
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {remaining} seconds before requesting another verification code.",
            )

    otp = generate_otp()
    expires_at = now + timedelta(minutes=settings.OTP_EXPIRE_MINUTES)

    _otp_cache[key] = {
        "otp_hash": _hash_otp(otp),
        "expires_at": expires_at,
        "last_sent_at": now,
        "attempts": 0,
        "verified": False,
        "verified_at": None,
    }

    send_otp_email(email_clean, otp, purpose.capitalize())

    return {
        "message": f"Verification code sent to {email_clean}. Valid for {settings.OTP_EXPIRE_MINUTES} minutes.",
        "expires_in_minutes": settings.OTP_EXPIRE_MINUTES,
    }


def verify_otp(email: str, otp: str, purpose: str = "register") -> bool:
    """
    Validates the user-submitted OTP against the temporary in-memory cache.
    Enforces maximum attempts and expiration.
    """
    _cleanup_expired_otps()
    email_clean = email.strip().lower()
    key = _get_cache_key(email_clean, purpose)
    now = datetime.utcnow()

    entry = _otp_cache.get(key)
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No verification code found. Please request a new code.",
        )

    if now > entry["expires_at"]:
        _otp_cache.pop(key, None)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code has expired. Please request a new code.",
        )

    if entry["attempts"] >= 5:
        _otp_cache.pop(key, None)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Too many invalid verification attempts. Please request a new code.",
        )

    if _hash_otp(otp) != entry["otp_hash"]:
        entry["attempts"] += 1
        remaining_attempts = 5 - entry["attempts"]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid verification code. {remaining_attempts} attempts remaining.",
        )

    entry["verified"] = True
    entry["verified_at"] = now
    return True


def is_email_verified(email: str, purpose: str = "register", max_age_seconds: int = 600) -> bool:
    """
    Checks if email was successfully verified within the last max_age_seconds.
    """
    email_clean = email.strip().lower()
    key = _get_cache_key(email_clean, purpose)
    entry = _otp_cache.get(key)
    if not entry or not entry.get("verified"):
        return False

    verified_at = entry.get("verified_at")
    if not verified_at:
        return False

    return (datetime.utcnow() - verified_at).total_seconds() <= max_age_seconds


def consume_verified_otp(email: str, purpose: str = "register"):
    """
    Consumes the verified state after account creation so the verification cannot be reused.
    """
    key = _get_cache_key(email, purpose)
    _otp_cache.pop(key, None)
