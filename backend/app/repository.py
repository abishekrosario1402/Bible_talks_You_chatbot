from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .models import BibleBook, BibleVerse, ChatSession, StoredChatMessage
from .settings import settings


def get_or_create_session(
    db: Session, session_id: str | None, language: str
) -> ChatSession:
    session = db.get(ChatSession, session_id) if session_id else None
    if session:
        return session

    session = ChatSession(id=session_id, language=language) if session_id else ChatSession(language=language)
    db.add(session)
    db.flush()
    return session


def save_message(db: Session, session_id: str, role: str, content: str, language: str) -> None:
    db.add(
        StoredChatMessage(
            session_id=session_id,
            role=role,
            content=content,
            language=language,
        )
    )


def find_relevant_verses(
    db: Session, query: str, language: str = "ta", limit: int = 6
) -> list[BibleVerse]:
    words = [word.strip(" ,.;:!?()[]{}\"'") for word in query.split()]
    words = [word for word in words if len(word) >= 2][:5]
    if not words:
        return []

    conditions = [BibleVerse.text.ilike(f"%{word}%") for word in words]
    conditions.extend(BibleBook.name_en.ilike(f"%{word}%") for word in words)
    conditions.extend(BibleBook.name_ta.ilike(f"%{word}%") for word in words)

    statement = (
        select(BibleVerse)
        .join(BibleBook)
        .where(BibleVerse.language == language)
        .where(BibleVerse.translation == settings.bible_translation)
        .where(or_(*conditions))
        .order_by(BibleBook.catholic_order, BibleVerse.chapter, BibleVerse.verse)
        .limit(limit)
    )
    return list(db.scalars(statement))


def format_verse_context(verses: list[BibleVerse]) -> str:
    if not verses:
        return ""

    lines = []
    for verse in verses:
        lines.append(
            f"{verse.book.name_ta} {verse.chapter}:{verse.verse} - {verse.text}"
        )
    return "\n".join(lines)
