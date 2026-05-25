from datetime import datetime
import csv, io
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, joinedload
from .config import settings
from .db import Base, engine, get_db
from .models import AppUser, Timesheet, TimeEntry
from .schemas import UserOut, TimesheetCreate, TimesheetOut, StatusUpdate
from .auth import get_current_user, require_admin
from .emailer import send_email, format_timesheet

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Employee Timesheet Portal API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def calc_hours(start, end, break_minutes: int) -> float:
    start_dt = datetime.combine(datetime.today(), start)
    end_dt = datetime.combine(datetime.today(), end)
    minutes = (end_dt - start_dt).total_seconds() / 60 - break_minutes
    if minutes < 0:
        raise HTTPException(status_code=400, detail="End time must be after start time and break cannot exceed worked time")
    return round(minutes / 60, 2)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/me", response_model=UserOut)
def me(user: AppUser = Depends(get_current_user)):
    return user

@app.post("/timesheets", response_model=TimesheetOut)
async def create_timesheet(payload: TimesheetCreate, db: Session = Depends(get_db), user: AppUser = Depends(get_current_user)):
    if payload.employee_email.lower() != user.email.lower():
        raise HTTPException(status_code=403, detail="Employee email must match logged-in account")
    if payload.week_end < payload.week_start:
        raise HTTPException(status_code=400, detail="Week end date must be after week start date")
    ts = Timesheet(user_id=user.id, employee_name=payload.employee_name, employee_email=user.email, week_start=payload.week_start, week_end=payload.week_end)
    total = 0.0
    for entry in payload.entries:
        hours = calc_hours(entry.start_time, entry.end_time, entry.break_minutes)
        total += hours
        ts.entries.append(TimeEntry(**entry.model_dump(), total_hours=hours))
    ts.total_hours = round(total, 2)
    db.add(ts); db.commit(); db.refresh(ts)
    text = format_timesheet(ts)
    await send_email(settings.admin_email, f"New timesheet submitted by {ts.employee_name}", text)
    await send_email(user.email, "Timesheet submitted successfully", f"Your timesheet was submitted successfully.\n\n{text}")
    return ts

@app.get("/timesheets", response_model=list[TimesheetOut])
def list_my_timesheets(db: Session = Depends(get_db), user: AppUser = Depends(get_current_user)):
    return db.query(Timesheet).options(joinedload(Timesheet.entries)).filter(Timesheet.user_id == user.id).order_by(Timesheet.submitted_at.desc()).all()

@app.get("/timesheets/{timesheet_id}", response_model=TimesheetOut)
def get_timesheet(timesheet_id: int, db: Session = Depends(get_db), user: AppUser = Depends(get_current_user)):
    ts = db.query(Timesheet).options(joinedload(Timesheet.entries)).filter(Timesheet.id == timesheet_id).first()
    if not ts or (ts.user_id != user.id and not user.is_admin):
        raise HTTPException(status_code=404, detail="Timesheet not found")
    return ts

@app.get("/admin/timesheets", response_model=list[TimesheetOut])
def admin_timesheets(employee: str | None = Query(None), start: str | None = Query(None), end: str | None = Query(None), db: Session = Depends(get_db), admin: AppUser = Depends(require_admin)):
    q = db.query(Timesheet).options(joinedload(Timesheet.entries))
    if employee:
        q = q.filter(Timesheet.employee_email.ilike(f"%{employee}%"))
    if start:
        q = q.filter(Timesheet.week_start >= start)
    if end:
        q = q.filter(Timesheet.week_end <= end)
    return q.order_by(Timesheet.submitted_at.desc()).all()

@app.patch("/admin/timesheets/{timesheet_id}", response_model=TimesheetOut)
def update_status(timesheet_id: int, payload: StatusUpdate, db: Session = Depends(get_db), admin: AppUser = Depends(require_admin)):
    ts = db.query(Timesheet).options(joinedload(Timesheet.entries)).filter(Timesheet.id == timesheet_id).first()
    if not ts:
        raise HTTPException(status_code=404, detail="Timesheet not found")
    ts.status = payload.status
    ts.admin_note = payload.admin_note
    db.commit(); db.refresh(ts)
    return ts

@app.get("/admin/timesheets.csv")
def export_csv(db: Session = Depends(get_db), admin: AppUser = Depends(require_admin)):
    rows = db.query(Timesheet).order_by(Timesheet.submitted_at.desc()).all()
    f = io.StringIO(); writer = csv.writer(f)
    writer.writerow(["id", "employee", "email", "week_start", "week_end", "total_hours", "status", "submitted_at"])
    for t in rows:
        writer.writerow([t.id, t.employee_name, t.employee_email, t.week_start, t.week_end, float(t.total_hours), t.status.value, t.submitted_at])
    f.seek(0)
    return StreamingResponse(iter([f.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=timesheets.csv"})
