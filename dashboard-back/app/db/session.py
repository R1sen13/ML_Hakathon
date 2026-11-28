from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.base import Base


if settings.database_url.startswith("sqlite:///./"):
    Path("data").mkdir(exist_ok=True)

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db():
    with SessionLocal() as session:
        yield session


def create_database() -> None:
    # Импорт моделей нужен, чтобы SQLAlchemy зарегистрировал таблицы.
    from app.models import user  # noqa: F401

    Base.metadata.create_all(bind=engine)
