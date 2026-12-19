import os
from collections.abc import Generator
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker\

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent

# OS / Docker Compose env vars always take precedence (override=False)
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(ROOT_DIR / ".env")

def build_database_url() -> str | URL:
    raw_url = os.getenv("DATABASE_URL", "").strip()
    if raw_url:
        if raw_url.startswith("postgres://"):
            raw_url = raw_url.replace("postgres://", "postgresql+psycopg://", 1)
        elif raw_url.startswith("postgresql://"):
            raw_url = raw_url.replace("postgresql://", "postgresql+psycopg://", 1)

        if not raw_url.startswith("postgresql+psycopg://"):
            raise RuntimeError(
                "Invalid DATABASE_URL: only PostgreSQL ('postgresql+psycopg://...') is supported."
            )
        return raw_url

    user = os.getenv("POSTGRES_USER", "").strip()
    password = os.getenv("POSTGRES_PASSWORD", "")
    dbname = os.getenv("POSTGRES_DB", "").strip()
    host = os.getenv("POSTGRES_HOST", "localhost").strip() or "localhost"
    port_str = os.getenv("POSTGRES_PORT", "5432").strip() or "5432"

    missing = [
        name
        for name, value in (
            ("POSTGRES_USER", user),
            ("POSTGRES_PASSWORD", password),
            ("POSTGRES_DB", dbname),
        )
        if not value
    ]
    if missing:
        raise RuntimeError(
            f"Missing required PostgreSQL environment variables: {', '.join(missing)}. Copy .env.example to .env and fill them in (or set DATABASE_URL)."
        )

    try:
        port = int(port_str)
    except ValueError as exc:
        raise RuntimeError(f"POSTGRES_PORT must be an integer, got '{port_str}'.") from exc

    return URL.create(
        drivername="postgresql+psycopg",
        username=user,
        password=password,
        host=host,
        port=port,
        database=dbname,
    )


DATABASE_URL = build_database_url()

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    """SQLAlchemy 2.0 modern declarative base class."""
    pass


def get_db() -> Generator[Session, None, None]:
    """FastAPI request session dependency with guaranteed resource cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()