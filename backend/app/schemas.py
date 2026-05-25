from datetime import date, time, datetime
from pydantic import BaseModel, Field, EmailStr
from .models import TimesheetStatus

class UserOut(BaseModel):
    id: int
    email: EmailStr
    name: str | None = None
    is_admin: bool

class EntryCreate(BaseModel):
    entry_date: date
    project_name: str = Field(min_length=1, max_length=255)
    start_time: time
    end_time: time
    break_minutes: int = Field(default=0, ge=0, le=1440)
    notes: str | None = None

class EntryOut(EntryCreate):
    id: int
    total_hours: float
    class Config:
        from_attributes = True

class TimesheetCreate(BaseModel):
    employee_name: str = Field(min_length=1, max_length=255)
    employee_email: EmailStr
    week_start: date
    week_end: date
    entries: list[EntryCreate] = Field(min_length=1)

class TimesheetOut(BaseModel):
    id: int
    employee_name: str
    employee_email: EmailStr
    week_start: date
    week_end: date
    total_hours: float
    status: TimesheetStatus
    admin_note: str | None = None
    submitted_at: datetime
    entries: list[EntryOut] = []
    class Config:
        from_attributes = True

class StatusUpdate(BaseModel):
    status: TimesheetStatus
    admin_note: str | None = None
