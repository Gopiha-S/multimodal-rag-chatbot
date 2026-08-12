"""
Metadata store — PostgreSQL version via SQLAlchemy.
Drop-in replacement for the SQLite version; same function signatures.
"""
import uuid
import time
from sqlalchemy import (
    create_engine, Column, String, Text, Float, Integer, text
)
from sqlalchemy.orm import sessionmaker, declarative_base

from config import settings

engine = create_engine(settings.postgres_url, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class Attachment(Base):
    __tablename__ = "attachments"
    id = Column(String, primary_key=True)
    conversation_id = Column(String)
    modality = Column(String, nullable=False)
    source_ref = Column(Text, nullable=False)
    extracted_text = Column(Text, nullable=True)
    faiss_record_id = Column(Integer)
    created_at = Column(Float, nullable=False)


class Message(Base):
    __tablename__ = "messages"
    id = Column(String, primary_key=True)
    conversation_id = Column(String, nullable=False)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    image_url = Column(String, nullable=True)
    pdf_url = Column(String, nullable=True)
    audio_url = Column(String, nullable=True)
    created_at = Column(Float, nullable=False)


class Counter(Base):
    __tablename__ = "_counters"
    name = Column(String, primary_key=True)
    value = Column(Integer, nullable=False)


def init_db():
    Base.metadata.create_all(engine)
    with engine.connect() as conn:
        try:
            trans = conn.begin()
            conn.execute(text("ALTER TABLE messages ADD COLUMN IF NOT EXISTS audio_url VARCHAR;"))
            trans.commit()
        except Exception as e:
            print(f"[db init] Alter table info/error (normal if column exists): {e}")
            try:
                trans.rollback()
            except Exception:
                pass


def _session():
    return SessionLocal()


def create_attachment(
    conversation_id: str,
    modality: str,
    source_ref: str,
    faiss_record_id: int,
    extracted_text: str | None = None,
) -> str:
    attachment_id = str(uuid.uuid4())
    session = _session()
    try:
        att = Attachment(
            id=attachment_id,
            conversation_id=conversation_id,
            modality=modality,
            source_ref=source_ref,
            extracted_text=extracted_text,
            faiss_record_id=faiss_record_id,
            created_at=time.time(),
        )
        session.add(att)
        session.commit()
        return attachment_id
    finally:
        session.close()


def get_attachment(attachment_id: str) -> dict | None:
    session = _session()
    try:
        row = session.get(Attachment, attachment_id)
        if row is None:
            return None
        return {
            "id": row.id,
            "conversation_id": row.conversation_id,
            "modality": row.modality,
            "source_ref": row.source_ref,
            "extracted_text": row.extracted_text,
            "faiss_record_id": row.faiss_record_id,
            "created_at": row.created_at,
        }
    finally:
        session.close()


def add_message(
    conversation_id: str,
    role: str,
    content: str,
    image_url: str | None = None,
    pdf_url: str | None = None,
    audio_url: str | None = None,
) -> str:
    message_id = str(uuid.uuid4())
    session = _session()
    try:
        msg = Message(
            id=message_id,
            conversation_id=conversation_id,
            role=role,
            content=content,
            image_url=image_url,
            pdf_url=pdf_url,
            audio_url=audio_url,
            created_at=time.time(),
        )
        session.add(msg)
        session.commit()
        return message_id
    finally:
        session.close()


def get_conversation_history(conversation_id: str, limit: int = 20) -> list[dict]:
    session = _session()
    try:
        rows = (
            session.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
            .limit(limit)
            .all()
        )
        return [
            {
                "role": r.role,
                "content": r.content,
                "image_url": r.image_url,
                "pdf_url": r.pdf_url,
                "audio_url": r.audio_url,
                "created_at": r.created_at,
            }
            for r in rows
        ]
    finally:
        session.close()


def next_faiss_id() -> int:
    """Same behavior as SQLite version: returns previous value, starts at 0."""
    session = _session()
    try:
        row = session.get(Counter, "faiss_id")
        if row is None:
            session.add(Counter(name="faiss_id", value=1))
            session.commit()
            return 0
        old_val = row.value
        row.value = old_val + 1
        session.commit()
        return old_val
    finally:
        session.close()


def get_all_conversations() -> list[dict]:
    session = _session()
    try:
        result = session.execute(text("""
            SELECT m.conversation_id,
                   MAX(m.created_at) AS last_updated,
                   (SELECT content FROM messages m2
                    WHERE m2.conversation_id = m.conversation_id
                    ORDER BY created_at DESC LIMIT 1) AS last_message
            FROM messages m
            GROUP BY m.conversation_id
            ORDER BY last_updated DESC
        """))
        return [
            {
                "conversation_id": r.conversation_id,
                "last_updated": r.last_updated,
                "last_message": r.last_message,
            }
            for r in result
        ]
    finally:
        session.close()


def delete_conversation(conversation_id: str):
    session = _session()
    try:
        session.query(Message).filter(
            Message.conversation_id == conversation_id
        ).delete()
        session.query(Attachment).filter(
            Attachment.conversation_id == conversation_id
        ).delete()
        session.commit()
    finally:
        session.close()