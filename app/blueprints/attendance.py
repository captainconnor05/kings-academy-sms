from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.constants import ATTENDANCE_STATUSES
from app.extensions import db
from app.models import Attendance, SchoolClass, Student
from app.utils import parse_date

attendance_bp = Blueprint("attendance", __name__, url_prefix="/admin/attendance")


def _classes():
    return SchoolClass.query.order_by(SchoolClass.order_index).all()


@attendance_bp.route("/")
@login_required
def index():
    classes = _classes()
    class_id = request.args.get("class_id", type=int)
    if not class_id and classes:
        class_id = classes[0].id
    school_class = db.session.get(SchoolClass, class_id) if class_id else None
    selected_date = parse_date(request.args.get("date"), date.today())

    students = []
    records = {}
    summary = {"Present": 0, "Absent": 0, "Late": 0, "Excused": 0, "total": 0}
    if school_class:
        students = sorted(
            school_class.active_students, key=lambda s: (s.first_name, s.last_name)
        )
        rows = Attendance.query.filter_by(
            class_id=school_class.id, date=selected_date
        ).all()
        records = {row.student_id: row for row in rows}
        for student in students:
            record = records.get(student.id)
            if record:
                summary[record.status] = summary.get(record.status, 0) + 1
        summary["total"] = len(students)

    return render_template(
        "admin/attendance/index.html",
        classes=classes,
        school_class=school_class,
        selected_date=selected_date,
        students=students,
        records=records,
        summary=summary,
        statuses=ATTENDANCE_STATUSES,
    )


@attendance_bp.route("/take", methods=["GET", "POST"])
@login_required
def take():
    if request.method == "POST" and not current_user.can_edit_academics:
        abort(403)
    classes = _classes()
    if request.method == "POST":
        class_id = request.form.get("class_id", type=int)
        selected_date = parse_date(request.form.get("date"), date.today())
        school_class = db.session.get(SchoolClass, class_id) if class_id else None
        if not school_class:
            flash("Select a class before saving attendance.", "danger")
            return redirect(url_for("attendance.index"))
        if selected_date > date.today():
            flash("Attendance cannot be recorded for a future date.", "danger")
            return redirect(
                url_for(
                    "attendance.index",
                    class_id=school_class.id,
                    date=selected_date.isoformat(),
                )
            )

        students = school_class.active_students
        existing = {
            row.student_id: row
            for row in Attendance.query.filter_by(
                class_id=school_class.id, date=selected_date
            ).all()
        }
        saved = 0
        for student in students:
            status = request.form.get(f"status_{student.id}", "Present")
            if status not in ATTENDANCE_STATUSES:
                status = "Present"
            note = (request.form.get(f"note_{student.id}") or "").strip() or None
            record = existing.get(student.id)
            if record:
                record.status = status
                record.note = note
                record.recorded_by_id = current_user.id
            else:
                db.session.add(
                    Attendance(
                        student_id=student.id,
                        class_id=school_class.id,
                        date=selected_date,
                        status=status,
                        note=note,
                        recorded_by_id=current_user.id,
                    )
                )
            saved += 1
        db.session.commit()
        flash(
            f"Attendance saved for {school_class.name} on "
            f"{selected_date.strftime('%d %b %Y')} ({saved} learners).",
            "success",
        )
        return redirect(
            url_for(
                "attendance.index",
                class_id=school_class.id,
                date=selected_date.isoformat(),
            )
        )

    class_id = request.args.get("class_id", type=int)
    if not class_id and classes:
        class_id = classes[0].id
    school_class = db.session.get(SchoolClass, class_id) if class_id else None
    selected_date = parse_date(request.args.get("date"), date.today())
    students = (
        sorted(school_class.active_students, key=lambda s: (s.first_name, s.last_name))
        if school_class
        else []
    )
    records = {}
    if school_class:
        records = {
            row.student_id: row
            for row in Attendance.query.filter_by(
                class_id=school_class.id, date=selected_date
            ).all()
        }
    return render_template(
        "admin/attendance/take.html",
        classes=classes,
        school_class=school_class,
        selected_date=selected_date,
        students=students,
        records=records,
        statuses=ATTENDANCE_STATUSES,
    )


@attendance_bp.route("/report")
@login_required
def report():
    classes = _classes()
    class_id = request.args.get("class_id", type=int)
    school_class = db.session.get(SchoolClass, class_id) if class_id else None
    start = parse_date(request.args.get("start"), date.today().replace(day=1))
    end = parse_date(request.args.get("end"), date.today())

    rows = []
    totals = {"Present": 0, "Absent": 0, "Late": 0, "Excused": 0, "total": 0}
    if school_class:
        students = sorted(
            school_class.active_students, key=lambda s: (s.first_name, s.last_name)
        )
        for student in students:
            records = Attendance.query.filter(
                Attendance.student_id == student.id,
                Attendance.date >= start,
                Attendance.date <= end,
            ).all()
            counts = {status: 0 for status in ATTENDANCE_STATUSES}
            for record in records:
                counts[record.status] = counts.get(record.status, 0) + 1
            total = sum(counts.values())
            attended = counts["Present"] + counts["Late"]
            percentage = round((attended / total) * 100, 1) if total else 0
            rows.append(
                {
                    "student": student,
                    "counts": counts,
                    "total": total,
                    "percentage": percentage,
                }
            )
            for status in ATTENDANCE_STATUSES:
                totals[status] += counts[status]
            totals["total"] += total

    return render_template(
        "admin/attendance/report.html",
        classes=classes,
        school_class=school_class,
        start=start,
        end=end,
        rows=rows,
        totals=totals,
        statuses=ATTENDANCE_STATUSES,
    )
