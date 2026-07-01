from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine
from app.models import *  # noqa: F401,F403 — registers all models with Base
from app.database import Base
from app.api import auth, assignments, dashboard, reports, chat
from app.graph.knowledge_graph import get_maths_graph

app = FastAPI(title="EduTrace API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(assignments.router)
app.include_router(dashboard.router)
app.include_router(reports.router)
app.include_router(chat.router)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    # Add columns that may not exist on older DB instances (safe to run repeatedly)
    from sqlalchemy import text
    with engine.connect() as conn:
        conn.execute(text("ALTER TABLE students ADD COLUMN IF NOT EXISTS parent_email VARCHAR"))
        conn.commit()
    get_maths_graph()  # warm the knowledge graph cache


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/graph/concepts")
def get_concepts(subject: str = "maths"):
    from app.graph.knowledge_graph import get_concept_display_names, get_all_concept_ids
    ids = get_all_concept_ids(subject)
    display = get_concept_display_names(subject)
    return [{"id": cid, "display_name": display[cid]} for cid in ids]
