import argparse
import csv
from pathlib import Path

from sqlalchemy import select

from .database import SessionLocal, init_db
from .models import BibleBook, BibleVerse
from .settings import settings


REQUIRED_COLUMNS = {
    "book_code",
    "book_name_en",
    "book_name_ta",
    "testament",
    "catholic_order",
    "chapter",
    "verse",
    "text",
}


def import_csv(path: Path, translation: str, source: str | None) -> int:
    init_db()
    imported = 0

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = REQUIRED_COLUMNS.difference(reader.fieldnames or [])
        if missing:
            missing_list = ", ".join(sorted(missing))
            raise ValueError(f"CSV is missing required columns: {missing_list}")

        with SessionLocal() as db:
            for row in reader:
                book = db.scalar(
                    select(BibleBook).where(BibleBook.code == row["book_code"])
                )
                if not book:
                    book = BibleBook(
                        code=row["book_code"],
                        name_en=row["book_name_en"],
                        name_ta=row["book_name_ta"],
                        testament=row["testament"],
                        catholic_order=int(row["catholic_order"]),
                    )
                    db.add(book)
                    db.flush()

                verse = db.scalar(
                    select(BibleVerse)
                    .where(BibleVerse.book_id == book.id)
                    .where(BibleVerse.chapter == int(row["chapter"]))
                    .where(BibleVerse.verse == int(row["verse"]))
                    .where(BibleVerse.language == "ta")
                    .where(BibleVerse.translation == translation)
                )
                if not verse:
                    verse = BibleVerse(
                        book_id=book.id,
                        chapter=int(row["chapter"]),
                        verse=int(row["verse"]),
                        text=row["text"],
                        language="ta",
                        translation=translation,
                        canon="catholic",
                        source=source,
                    )
                    db.add(verse)
                    imported += 1
                else:
                    verse.text = row["text"]
                    verse.source = source

            db.commit()

    return imported


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import a licensed Tamil Catholic Bible CSV into PostgreSQL."
    )
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--translation", default=settings.bible_translation)
    parser.add_argument("--source", default=None)
    args = parser.parse_args()

    count = import_csv(args.csv_path, args.translation, args.source)
    print(f"Imported {count} new verses for {args.translation}.")


if __name__ == "__main__":
    main()

