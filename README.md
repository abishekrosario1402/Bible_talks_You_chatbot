# Bible AI Voice Chat

A full-stack Bible AI chatbot with typed chat, microphone input, and spoken replies.

## Stack

- React + Vite + TypeScript
- Tailwind CSS
- Python FastAPI
- SQLite by default for local development; PostgreSQL optional
- OpenAI Responses API, speech-to-text, and text-to-speech

## Setup

### Easiest local run on Windows

From the repository root:

```powershell
.\run-dev.ps1
```

The script creates `.env` from `.env.example` if needed, uses a local SQLite
database, installs missing frontend/backend dependencies, and opens separate
terminals for the FastAPI backend and Vite frontend.

Open `http://localhost:5173`.

Requirements:

- Python 3.11+ on PATH, for the backend.
- Node.js LTS, for the frontend.
- A real `OPENAI_API_KEY` in `.env`, for chat, speech, and transcription.

Useful options:

```powershell
.\run-dev.ps1 -FrontendOnly
.\run-dev.ps1 -UsePostgres
.\run-dev.ps1 -SkipInstall
.\run-dev.ps1 -StopExisting
```

### Manual setup

1. Create a `.env` file from `.env.example` and add `OPENAI_API_KEY`.
2. Optional: use PostgreSQL instead of the default SQLite database:

```powershell
docker compose up -d postgres
```

Then set `DATABASE_URL` in `.env` to:

```powershell
DATABASE_URL=postgresql+psycopg://bible_ai:bible_ai@localhost:5433/bible_ai
```

3. Install the frontend:

```powershell
cd frontend
npm install
```

4. Install the backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

5. Run the backend:

```powershell
cd backend
uvicorn app.main:app --reload --port 8000
```

6. Run the frontend:

```powershell
cd frontend
npm run dev
```

Open `http://localhost:5173`.

## Environment

The backend reads `.env` from the repository root or your shell environment.

- `OPENAI_API_KEY`: required.
- `OPENAI_MODEL`: defaults to `gpt-4o-mini`.
- `OPENAI_TRANSCRIBE_MODEL`: defaults to `gpt-4o-transcribe`.
- `OPENAI_TTS_MODEL`: defaults to `gpt-4o-mini-tts`.
- `OPENAI_TTS_VOICE`: defaults to `alloy`.
- `FRONTEND_ORIGIN`: defaults to `http://localhost:5173`.
- `DATABASE_URL`: defaults to a local SQLite database at `data/bible_ai.local.db`.
- `BIBLE_TRANSLATION`: defaults to `Tamil Catholic Bible`.

## Troubleshooting

If chat returns `429 Too Many Requests`, OpenAI is rate-limiting the API key,
project, or selected model. Check the OpenAI project's billing/usage, wait for
the rate limit to reset, or change `OPENAI_MODEL` in `.env` to a model with
available quota. Restart the backend after editing `.env`.

## Tamil Catholic Bible Import

The app is ready for a Tamil Catholic Bible database, but this repo does not
bundle the full text because Catholic Bible translations are commonly licensed.
Use a CSV that you have rights to use.

CSV columns:

```csv
book_code,book_name_en,book_name_ta,testament,catholic_order,chapter,verse,text
```

Import:

```powershell
cd backend
python -m app.import_tamil_catholic_bible ..\data\your-tamil-catholic-bible.csv --source "Licensed source name"
```

There is a tiny format sample at `data/tamil_catholic_bible.sample.csv`.
