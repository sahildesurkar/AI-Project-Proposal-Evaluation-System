"""
create_admin.py
───────────────
Utility script to quickly create or promote an admin user.

Usage:
  cd backend
  venv\Scripts\activate
  python create_admin.py
"""

import sys
import os

# Add backend directory to python path
sys.path.insert(0, os.path.dirname(__file__))

from database import SessionLocal
from models import User
from core.security import hash_password

def main():
    print("=" * 45)
    print("   Similarity Detection System - Create Admin")
    print("=" * 45)

    name = input("Enter Admin Full Name: ").strip()
    email = input("Enter Admin Email: ").strip().lower()
    password = input("Enter Password: ").strip()

    if not name or not email or not password:
        print("❌ Error: All fields are required.")
        return

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user:
            confirm = input(f"User with email '{email}' already exists. Promote to admin and update password? (y/n): ")
            if confirm.lower() == 'y':
                user.name = name
                user.role = "admin"
                user.password = hash_password(password)
                db.commit()
                print(f"✅ User '{email}' has been promoted to Admin!")
            else:
                print("Cancelled.")
        else:
            new_admin = User(
                name=name,
                email=email,
                password=hash_password(password),
                role="admin"
            )
            db.add(new_admin)
            db.commit()
            print(f"✅ Admin account created successfully for '{email}'!")
    finally:
        db.close()

if __name__ == "__main__":
    main()
