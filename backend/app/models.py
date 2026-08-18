import uuid
from typing import List

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    title: Mapped[str] = mapped_column(String(255), nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="ta", nullable=False)
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())

    messages: Mapped[List["StoredChatMessage"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class StoredChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("chat_sessions.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="ta", nullable=False)
    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())

    session: Mapped[ChatSession] = relationship(back_populates="messages")


class BibleBook(Base):
    __tablename__ = "bible_books"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_ta: Mapped[str] = mapped_column(String(120), nullable=False)
    testament: Mapped[str] = mapped_column(String(32), nullable=False)
    catholic_order: Mapped[int] = mapped_column(Integer, nullable=False)

    verses: Mapped[List["BibleVerse"]] = relationship(back_populates="book")


class BibleVerse(Base):
    __tablename__ = "bible_verses"
    __table_args__ = (
        UniqueConstraint(
            "book_id",
            "chapter",
            "verse",
            "language",
            "translation",
            name="uq_bible_verse_translation",
        ),
        Index("ix_bible_verses_lookup", "language", "translation", "chapter", "verse"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("bible_books.id"), index=True)
    chapter: Mapped[int] = mapped_column(Integer, nullable=False)
    verse: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="ta", nullable=False)
    translation: Mapped[str] = mapped_column(String(120), nullable=False)
    canon: Mapped[str] = mapped_column(String(32), default="catholic", nullable=False)
    source: Mapped[str] = mapped_column(String(255), nullable=True)

    book: Mapped[BibleBook] = relationship(back_populates="verses")
