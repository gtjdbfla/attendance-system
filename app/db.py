import datetime as dt
import os

import numpy as np
from sqlalchemy import DateTime, Float, ForeignKey, LargeBinary, String, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

DB_PATH = os.environ.get("DB_PATH", "data/attendance.db")

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Person(Base):
    __tablename__ = "people"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    embedding: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    photo: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.now)

    attendance_records: Mapped[list["Attendance"]] = relationship(back_populates="person", cascade="all, delete-orphan")

    def embedding_array(self) -> np.ndarray:
        return np.frombuffer(self.embedding, dtype=np.float32)


class Attendance(Base):
    __tablename__ = "attendance"

    id: Mapped[int] = mapped_column(primary_key=True)
    person_id: Mapped[int] = mapped_column(ForeignKey("people.id"))
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    checked_at: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.now)
    checked_out_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)

    person: Mapped["Person"] = relationship(back_populates="attendance_records")


def init_db() -> None:
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    Base.metadata.create_all(engine)

    # Lightweight migrations: add columns introduced after the initial schema
    # to any pre-existing attendance.db, without wiping existing data.
    inspector = inspect(engine)
    if "attendance" in inspector.get_table_names():
        columns = {col["name"] for col in inspector.get_columns("attendance")}
        if "checked_out_at" not in columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE attendance ADD COLUMN checked_out_at DATETIME"))
    if "people" in inspector.get_table_names():
        columns = {col["name"] for col in inspector.get_columns("people")}
        if "photo" not in columns:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE people ADD COLUMN photo BLOB"))


def get_session() -> Session:
    return SessionLocal()


def embedding_to_bytes(vec: np.ndarray) -> bytes:
    return vec.astype(np.float32).tobytes()
