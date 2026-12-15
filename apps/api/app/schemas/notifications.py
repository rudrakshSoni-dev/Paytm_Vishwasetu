from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str
    title: str
    body: str
    link: str | None
    due_at: date | None
    read_at: datetime | None
    created_at: datetime


class RefreshOut(BaseModel):
    created: int


class JobOut(BaseModel):
    users: int
    created: int
