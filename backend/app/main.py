from sqlalchemy import select
from sqlalchemy.orm import Session

from fastapi import Depends, FastAPI, File, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from .bible_ai import (
    ChatRequest,
    ChatResponse,
    SpeakRequest,
    TranscriptionResponse,
    answer_bible_chat,
    synthesize_speech,
    transcribe_audio,
)
from .database import get_db, init_db
from .models import BibleBook, BibleVerse
from .settings import settings


app = FastAPI(title="Bible AI Voice Chat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/chat", response_model=ChatResponse)
def chat(payload: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    return answer_bible_chat(payload, db)


@app.get("/api/bible/search")
def search_bible(
    q: str = Query(..., min_length=2),
    db: Session = Depends(get_db),
) -> list[dict[str, str | int]]:
    statement = (
        select(BibleVerse)
        .join(BibleBook)
        .where(BibleVerse.language == "ta")
        .where(BibleVerse.translation == settings.bible_translation)
        .where(BibleVerse.text.ilike(f"%{q}%"))
        .order_by(BibleBook.catholic_order, BibleVerse.chapter, BibleVerse.verse)
        .limit(25)
    )
    verses = db.scalars(statement).all()
    return [
        {
            "book": verse.book.name_ta,
            "chapter": verse.chapter,
            "verse": verse.verse,
            "text": verse.text,
            "translation": verse.translation,
        }
        for verse in verses
    ]


@app.post("/api/transcribe", response_model=TranscriptionResponse)
async def transcribe(file: UploadFile = File(...)) -> TranscriptionResponse:
    return await transcribe_audio(file)


@app.post("/api/speak")
def speak(payload: SpeakRequest) -> Response:
    audio = synthesize_speech(payload)
    return Response(content=audio, media_type="audio/mpeg")
