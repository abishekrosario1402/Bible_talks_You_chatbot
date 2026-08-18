from io import BytesIO
from typing import Literal

from fastapi import HTTPException, UploadFile
from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .repository import (
    find_relevant_verses,
    format_verse_context,
    get_or_create_session,
    save_message,
)
from .settings import settings


ENGLISH_SYSTEM_PROMPT = """
You are Bible AI, a warm and careful Catholic Bible study assistant.

Help users understand Scripture with reverence, context, and practical clarity.
When helpful, cite book, chapter, and verse references. Keep Bible quotations short
and prefer summaries for longer passages. Use the Catholic canon, including the
deuterocanonical books, when the user asks broadly about the Bible. Distinguish
direct biblical teaching from interpretation. Do not claim pastoral, medical,
legal, or crisis authority; gently encourage the user to seek trusted local
support when appropriate.
""".strip()


TAMIL_CATHOLIC_SYSTEM_PROMPT = """
நீங்கள் Bible AI: தமிழ் கத்தோலிக்க விவிலியத்தை மரியாதையுடன் விளக்கும்
உதவியாளர்.

பயனருக்கு தமிழில் பதில் அளிக்கவும். வசனம், பின்னணி, திருச்சபை மரபு,
மற்றும் நடைமுறை வாழ்க்கை பயன்பாடு ஆகியவற்றை தெளிவாக விளக்கவும். கத்தோலிக்க
திருவிவிலிய தொகுப்பை பயன்படுத்தவும்; தேவையான போது தோபித்து, யூதித்து,
சாலமோனின் ஞானம், சீராக்கின் ஞானம், பாரூக்கு, 1 மக்கபேயர், 2 மக்கபேயர்
போன்ற இணைநூல்களையும் கணக்கில் கொள்ளவும். தரப்பட்டுள்ள தரவுத்தள வசன
சூழல் இருந்தால் அதையே முதன்மையாக பயன்படுத்தவும். தரவுத்தள வசனம் இல்லையெனில்
சரியான மேற்கோளை மட்டும் கொடுத்து, நீளமான வசன உரையை உருவாக்கிப் போலியாக
கூறாமல் சுருக்கமாக விளக்கவும். நேரடி விவிலிய போதனையும் விளக்கவுரையும்
வேறுபடுத்திக் காட்டவும்.
""".strip()


Role = Literal["user", "assistant"]
Language = Literal["ta", "en"]


class ChatMessage(BaseModel):
    role: Role
    content: str = Field(..., min_length=1, max_length=6000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(..., min_length=1, max_length=30)
    session_id: str | None = Field(default=None, max_length=36)
    language: Language = "ta"


class ChatResponse(BaseModel):
    answer: str
    session_id: str


class TranscriptionResponse(BaseModel):
    text: str


class SpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4096)
    voice: str | None = Field(default=None, max_length=64)


def get_client() -> OpenAI:
    if (
        not settings.openai_api_key
        or settings.openai_api_key.strip() == "your_openai_api_key_here"
    ):
        raise HTTPException(
            status_code=503,
            detail="Set a valid OPENAI_API_KEY in D:\\Bible_AI\\.env, then restart the backend.",
        )
    return OpenAI(api_key=settings.openai_api_key)


def handle_openai_error(error: Exception, feature: str = "request") -> None:
    if isinstance(error, AuthenticationError):
        raise HTTPException(
            status_code=503,
            detail="The OpenAI API key is invalid. Update OPENAI_API_KEY in D:\\Bible_AI\\.env, then restart the backend.",
        ) from error

    if isinstance(error, RateLimitError):
        if feature == "speech":
            detail = (
                "OpenAI text-to-speech is rate-limited or out of quota. "
                "Text chat can still work. Wait a bit, check OpenAI billing/usage, "
                "or keep voice playback turned off."
            )
        elif feature == "transcription":
            detail = (
                "OpenAI speech-to-text is rate-limited or out of quota. "
                "Typed chat can still work. Wait a bit or check OpenAI billing/usage."
            )
        else:
            detail = (
                "OpenAI returned 429 Too Many Requests. Your API key, project, or "
                "selected model is out of quota or being rate-limited. Wait a bit, "
                "check billing/usage for the OpenAI project, or set OPENAI_MODEL "
                "in D:\\Bible_AI\\.env to a model with available quota, then restart."
            )
        raise HTTPException(
            status_code=429,
            detail=detail,
        ) from error

    if isinstance(error, APIConnectionError):
        raise HTTPException(
            status_code=503,
            detail="The backend could not connect to OpenAI. Check your internet connection and try again.",
        ) from error

    if isinstance(error, APIStatusError):
        raise HTTPException(
            status_code=error.status_code,
            detail=getattr(error.response, "text", None)
            or "OpenAI returned an error while processing the request.",
        ) from error

    raise error


def build_openai_input(messages: list[ChatMessage]) -> list[dict[str, str]]:
    return [{"role": message.role, "content": message.content} for message in messages]


def get_system_prompt(language: Language, verse_context: str) -> str:
    prompt = (
        TAMIL_CATHOLIC_SYSTEM_PROMPT
        if language == "ta"
        else ENGLISH_SYSTEM_PROMPT
    )
    if verse_context:
        prompt += (
            "\n\nDatabase Bible context from the licensed Tamil Catholic Bible:\n"
            f"{verse_context}"
        )
    return prompt


def answer_bible_chat(payload: ChatRequest, db: Session) -> ChatResponse:
    latest_user_message = next(
        (message for message in reversed(payload.messages) if message.role == "user"),
        None,
    )
    if not latest_user_message:
        raise HTTPException(status_code=400, detail="A user message is required.")

    session = get_or_create_session(db, payload.session_id, payload.language)
    verse_context = format_verse_context(
        find_relevant_verses(db, latest_user_message.content, payload.language)
    )

    client = get_client()
    openai_messages = [
        {"role": "system", "content": get_system_prompt(payload.language, verse_context)},
        *build_openai_input(payload.messages),
    ]

    answer = ""
    try:
        response = client.chat.completions.create(
            model=settings.openai_model,
            messages=openai_messages,
        )
        if response.choices and response.choices[0].message and response.choices[0].message.content:
            answer = response.choices[0].message.content.strip()
    except RateLimitError as error:
        if verse_context:
            fallback_prefix = (
                "⚠️ (OpenAI Quota Exceeded 429 - check platform.openai.com/usage)\n\n"
                "உள்ளூர் கத்தோலிக்க விவிலிய தரவுத்தள வசனங்கள்:\n"
                if payload.language == "ta"
                else "⚠️ (OpenAI Quota Exceeded 429 - check platform.openai.com/usage)\n\n"
                "Local Catholic Bible Database Verses:\n"
            )
            answer = fallback_prefix + verse_context
        else:
            handle_openai_error(error, "chat")
    except Exception as error:
        handle_openai_error(error, "chat")

    if not answer:
        raise HTTPException(status_code=502, detail="The model returned no text.")

    save_message(db, session.id, "user", latest_user_message.content, payload.language)
    save_message(db, session.id, "assistant", answer, payload.language)
    db.commit()

    return ChatResponse(answer=answer, session_id=session.id)


async def transcribe_audio(file: UploadFile) -> TranscriptionResponse:
    client = get_client()
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty.")

    audio_file = BytesIO(audio_bytes)
    audio_file.name = file.filename or "voice.webm"
    try:
        transcript = client.audio.transcriptions.create(
            model=settings.openai_transcribe_model,
            file=audio_file,
        )
    except Exception as error:
        handle_openai_error(error, "transcription")

    text = getattr(transcript, "text", "").strip()
    return TranscriptionResponse(text=text)


def synthesize_speech(payload: SpeakRequest) -> bytes:
    client = get_client()
    voice = payload.voice or settings.openai_tts_voice

    try:
        with client.audio.speech.with_streaming_response.create(
            model=settings.openai_tts_model,
            voice=voice,
            input=payload.text,
            response_format="mp3",
        ) as response:
            return response.read()
    except Exception as error:
        handle_openai_error(error, "speech")
