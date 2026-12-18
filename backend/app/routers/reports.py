import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import RiskFlag, Student, User
from app.security.dependencies import current_user, student_scope

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{name}.csv")
def csv_report(name: str, db: Session = Depends(get_db), user=Depends(current_user)):
    if name not in {"students", "risk"}:
        raise HTTPException(404, "Unknown report")
    q = select(Student, User).join(User, Student.user_id == User.id).order_by(Student.roll_no)
    q = student_scope(q, user, db)
    rows = db.execute(q).all()
    out = io.StringIO()
    writer = csv.writer(out)
    if name == "students":
        writer.writerow(["roll_no", "name", "department_id", "semester", "cgpa", "backlog_count", "mentor_id"])
        for s, u in rows:
            writer.writerow([s.roll_no, u.name, s.department_id, s.semester, s.cgpa, s.backlog_count, s.mentor_id])
    else:
        ids = [s.id for s, _ in rows]
        writer.writerow(["student_id", "kind", "severity", "reason", "created_at"])
        if ids:
            for f in db.scalars(
                select(RiskFlag).where(RiskFlag.student_id.in_(ids), RiskFlag.resolved.is_(False))
            ):
                writer.writerow([f.student_id, f.kind, f.severity, f.reason, f.created_at])
    return StreamingResponse(
        iter([out.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}_report.csv"'},
    )


@router.get("/{name}.pdf")
def pdf_report(name: str, db: Session = Depends(get_db), user=Depends(current_user)):
    if name not in {"students", "risk"}:
        raise HTTPException(404, "Unknown report")
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError:
        raise HTTPException(501, "PDF dependency unavailable; use CSV export")
    q = select(Student, User).join(User, Student.user_id == User.id).order_by(Student.roll_no)
    rows = db.execute(student_scope(q, user, db)).all()
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    _, height = A4
    c.setFont("Helvetica-Bold", 15)
    c.drawString(40, height - 45, f"YCCE ED-04 - {name.title()} Report ({len(rows)} scoped students)")
    c.setFont("Helvetica", 9)
    y = height - 75
    if name == "students":
        for s, u in rows:
            line = f"{s.roll_no} | {u.name} | Sem {s.semester} | CGPA {s.cgpa or '-'} | Backlogs {s.backlog_count}"
            c.drawString(40, y, line)
            y -= 15
            if y < 40:
                c.showPage()
                y = height - 45
                c.setFont("Helvetica", 9)
    else:
        student_map = {s.id: (s.roll_no, u.name) for s, u in rows}
        flags = (
            db.scalars(
                select(RiskFlag)
                .where(RiskFlag.student_id.in_(list(student_map)), RiskFlag.resolved.is_(False))
                .order_by(RiskFlag.severity.desc(), RiskFlag.student_id)
            ).all()
            if student_map
            else []
        )
        for f in flags:
            roll_no, sname = student_map[f.student_id]
            line = f"[{f.severity}] {roll_no} ({sname}) | {f.kind}: {f.reason[:90]}"
            c.drawString(40, y, line)
            y -= 15
            if y < 40:
                c.showPage()
                y = height - 45
                c.setFont("Helvetica", 9)
    c.save()
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}_report.pdf"'},
    )
