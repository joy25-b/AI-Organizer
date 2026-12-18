from typing import Optional
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, engine, get_db
from app.llm import extract_from_note
from app.models import ActionItem, Note
from app.schemas import ActionItemOut, ActionItemUpdate, NoteCreate, NoteOut

Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI Organiser API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


@app.post("/notes", response_model=NoteOut, status_code=201)
def create_note(payload: NoteCreate, db: Session = Depends(get_db)):
    extracted = extract_from_note(payload.raw_text)

    note = Note(
        title=payload.title.strip(),
        project=payload.project.strip() if payload.project else None,
        raw_text=payload.raw_text.strip(),
        summary=extracted.summary,
    )
    db.add(note)
    db.flush()  # assigns note.id before adding children

    for item in extracted.action_items:
        db.add(
            ActionItem(
                note_id=note.id,
                task=item.task,
                owner=item.owner,
                due_date=item.due_date,
                priority=item.priority,
            )
        )

    db.commit()
    db.refresh(note)
    return note


@app.get("/notes", response_model=list[NoteOut])
def list_notes(
    project: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(Note).order_by(Note.created_at.desc())
    if project:
        query = query.filter(Note.project == project)
    return query.all()


@app.get("/action-items", response_model=list[ActionItemOut])
def list_action_items(
    is_done: Optional[bool] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(ActionItem).order_by(ActionItem.is_done.asc(), ActionItem.created_at.desc())
    if is_done is not None:
        query = query.filter(ActionItem.is_done == is_done)
    if priority:
        query = query.filter(ActionItem.priority == priority.lower())
    return query.all()


@app.patch("/action-items/{item_id}", response_model=ActionItemOut)
def update_action_item(item_id: int, payload: ActionItemUpdate, db: Session = Depends(get_db)):
    item = db.query(ActionItem).filter(ActionItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Action item not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, value)

    db.commit()
    db.refresh(item)
    return item


@app.delete("/action-items/{item_id}", status_code=204)
def delete_action_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(ActionItem).filter(ActionItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Action item not found")
    db.delete(item)
    db.commit()
    return None
