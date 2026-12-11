"""
database.py
───────────
Sets up SQLAlchemy with MySQL.
- `engine`      : low-level DB connection
- `SessionLocal`: factory that creates one DB session per request
- `Base`        : parent class all our table models inherit from

Usage in route handlers:
    def some_route(db: Session = Depends(get_db)):
        ...
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from core.config import settings

# Create the SQLAlchemy engine using the DATABASE_URL from .env
engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,   # test connection before using (avoids stale connections)
    echo=False,           # set to True to log every SQL query (useful for debugging)
)

# Session factory — each request gets its own session
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class that all models extend
Base = declarative_base()


def get_db():
    """
    FastAPI dependency that provides a database session.
    The session is closed automatically after each request.

    Example usage in a router:
        @router.get("/items")
        def read_items(db: Session = Depends(get_db)):
            return db.query(Item).all()
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
