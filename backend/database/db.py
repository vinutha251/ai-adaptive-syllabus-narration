"""
Database connection setup.
Everyone on the team imports SessionLocal / engine / Base from HERE only --
that's the "single source of truth" rule that avoids the "everyone made
their own DB connection" mess.
"""

from sqlalchemy import create_engine
from sqlalchemy_utils import database_exists, create_database
from sqlalchemy.orm import sessionmaker, declarative_base
import sys, os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

if "mysql" in config.DATABASE_URL and not database_exists(config.DATABASE_URL):
    create_database(config.DATABASE_URL)

engine = create_engine(
    config.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in config.DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """Use like: db = next(get_db())  -- or as a context manager in routes."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Creates all tables if they don't exist yet. Call once at startup."""
    import database.models  # noqa: F401  (registers models with Base)
    Base.metadata.create_all(bind=engine)
