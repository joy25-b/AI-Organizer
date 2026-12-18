from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator


Priority = Literal["low", "medium", "high"]


class ExtractedActionItem(BaseModel):
    task: str = Field(..., min_length=1)
    owner: Optional[str] = None
    due_date: Optional[str] = None
    priority: Priority = "medium"

    @field_validator("owner", "due_date", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        if isinstance(v, str) and v.strip().lower() in ("", "none", "null", "n/a", "unassigned", "tbd"):
            return None
        return v.strip() if isinstance(v, str) else v

    @field_validator("priority", mode="before")
    @classmethod
    def normalize_priority(cls, v):
        if isinstance(v, str):
            val = v.strip().lower()
            if val in ("low", "medium", "high"):
                return val
        return "medium"


class ExtractionResult(BaseModel):
    summary: str
    action_items: list[ExtractedActionItem] = Field(default_factory=list)
    used_fallback: bool = False
    warning: Optional[str] = None


class NoteCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    project: Optional[str] = Field(default=None, max_length=100)
    raw_text: str = Field(..., min_length=5)


class ActionItemOut(BaseModel):
    id: int
    note_id: int
    task: str
    owner: Optional[str] = None
    due_date: Optional[str] = None
    priority: str
    is_done: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ActionItemUpdate(BaseModel):
    task: Optional[str] = Field(default=None, min_length=1)
    owner: Optional[str] = None
    due_date: Optional[str] = None
    priority: Optional[Priority] = None
    is_done: Optional[bool] = None


class NoteOut(BaseModel):
    id: int
    title: str
    project: Optional[str] = None
    raw_text: str
    summary: str
    created_at: datetime
    action_items: list[ActionItemOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}
