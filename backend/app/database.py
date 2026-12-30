import os
from collections.abc import Generator

from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./perolgo.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, echo=False, connect_args=connect_args)


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)
    if DATABASE_URL.startswith("sqlite"):
        with engine.begin() as conn:
            cols = {row[1] for row in conn.execute(text("PRAGMA table_info(list_items)")).fetchall()}
            if cols and "item_type" not in cols:
                conn.execute(
                    text("ALTER TABLE list_items ADD COLUMN item_type VARCHAR(16) NOT NULL DEFAULT 'buy'")
                )


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
