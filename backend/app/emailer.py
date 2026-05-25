from email.message import EmailMessage
import aiosmtplib
from .config import settings
from .models import Timesheet

async def send_email(to: str, subject: str, body: str):
    if not settings.smtp_host or not settings.smtp_user or not settings.smtp_password:
        return
    message = EmailMessage()
    message["From"] = settings.smtp_from or settings.smtp_user
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    await aiosmtplib.send(
        message,
        hostname=settings.smtp_host,
        port=settings.smtp_port,
        username=settings.smtp_user,
        password=settings.smtp_password,
        start_tls=True,
    )

def format_timesheet(ts: Timesheet) -> str:
    lines = [
        f"Timesheet #{ts.id}",
        f"Employee: {ts.employee_name} <{ts.employee_email}>",
        f"Week: {ts.week_start} to {ts.week_end}",
        f"Total hours: {float(ts.total_hours):.2f}",
        f"Status: {ts.status.value}",
        "",
        "Entries:",
    ]
    for e in ts.entries:
        lines.append(f"- {e.entry_date}: {e.project_name}, {e.start_time}-{e.end_time}, break {e.break_minutes} min, total {float(e.total_hours):.2f}. {e.notes or ''}")
    return "\n".join(lines)
