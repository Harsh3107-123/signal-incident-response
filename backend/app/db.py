import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
engine = create_engine(URL.create("postgresql+psycopg", username="signal",
    password=os.environ["SIGNAL_PASSWORD"], host=os.getenv("SIGNAL_DB_HOST", "127.0.0.1"),
    port=int(os.getenv("SIGNAL_DB_PORT", "55432")),
    database="signal"), pool_pre_ping=True, connect_args={"connect_timeout": 3})

def session():
    with Session(engine) as db:
        yield db
