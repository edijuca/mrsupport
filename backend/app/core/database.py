from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings

_opcoes_engine: dict[str, object] = {"pool_pre_ping": True, "future": True}
if settings.database_url.startswith(("postgresql://", "postgresql+psycopg://")):
    _opcoes_engine.update(
        {"pool_size": 5, "max_overflow": 10, "pool_recycle": 1800}
    )

engine = create_engine(settings.database_url, **_opcoes_engine)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
