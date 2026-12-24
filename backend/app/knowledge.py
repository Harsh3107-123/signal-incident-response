"""Index the reviewed Markdown runbooks with: python -m app.knowledge"""
from functools import lru_cache
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .db import engine
from .models import Chunk

BOOKS = Path(__file__).resolve().parents[1] / "knowledge"
MODEL = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL, device="cpu", local_files_only=True)


def read_sections(folder):
    sections = []
    for path in sorted(folder.glob("*.md")):
        for section in path.read_text(encoding="utf-8").split("## "):
            if not section.strip():
                continue
            lines = section.strip().splitlines()
            if len(lines) != 3 or len(section) > 600:
                raise ValueError(f"{path.name}: expected a title, possible cause and check.")
            sections.append(Chunk(source="runbooks/" + path.name, content=section.strip()))
    if not sections:
        raise ValueError("No runbook sections found.")
    return sections


def index_books(db, folder=BOOKS):
    sections = read_sections(folder)
    vectors = encoder().encode([s.content for s in sections], normalize_embeddings=True)
    # Replace the managed runbooks in one transaction. Saved reports keep their own quotes.
    db.execute(delete(Chunk).where(Chunk.source.like("runbooks/%")))
    for section, vector in zip(sections, vectors, strict=True):
        section.embedding = vector
        db.add(section)
    db.flush()
    return len(sections)


def search(db, question):
    vector = encoder().encode(question, normalize_embeddings=True)
    distance = Chunk.embedding.cosine_distance(vector)
    query = (select(Chunk, distance).where(Chunk.source.like("runbooks/%"))
             .order_by(distance, Chunk.id).limit(3))
    return [{"source": row.source, "excerpt": row.content, "similarity": round(1 - score, 4)}
            for row, score in db.execute(query)]


if __name__ == "__main__":
    with Session(engine) as db:
        count = index_books(db)
        db.commit()
        print(f"Indexed {count} runbook sections.")
