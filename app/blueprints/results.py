from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import func

from app.constants import GRADE_SCALE
from app.extensions import db
from app.models import (
    Attendance,
    FeeStructure,
    Invoice,
    Result,
    SchoolClass,
    Student,
    Subject,
    Term,
)
from app.site_settings import load_settings
from app.terminal_report import build_terminal_report_docx
from app.utils import slugify

results_bp = Blueprint("results", __name__, url_prefix="/admin/results")


def _classes():
    return SchoolClass.query.order_by(SchoolClass.order_index).all()


def _terms():
    return Term.query.order_by(Term.academic_year.desc(), Term.name).all()


def _subjects_for_class(school_class):
    if not school_class:
        return []
    return (
        Subject.query.filter(
            Subject.level == school_class.level, Subject.active.is_(True)
        )
        .order_by(Subject.name)
        .all()
    )


def _remark_for(average):
    if average >= 80:
        return "Excellent performance. Keep up the outstanding work."
    if average >= 70:
        return "Very good performance. Aim even higher next term."
    if average >= 60:
        return "Good effort. Continue to work hard."
    if average >= 50:
        return "Fair performance. More practice and revision are needed."
    if average >= 40:
        return "Needs improvement. Please seek extra support."
    return "Below expectation. Close parental support is required."


@results_bp.route("/")
@login_required
def index():
    classes = _classes()
    terms = _terms()
    class_id = request.args.get("class_id", type=int)
    term_id = request.args.get("term_id", type=int)

    current = Term.query.filter_by(current=True).first()
    if not term_id and current:
        term_id = current.id
    school_class = db.session.get(SchoolClass, class_id) if class_id else None
    term = db.session.get(Term, term_id) if term_id else None

    subjects = _subjects_for_class(school_class)
    entry_counts = {}
    if school_class and term:
        rows = (
            db.session.query(Result.subject_id, func.count(Result.id))
            .filter(Result.class_id == school_class.id, Result.term_id == term.id)
            .group_by(Result.subject_id)
            .all()
        )
        entry_counts = dict(rows)

    students = []
    if school_class:
        students = sorted(
            school_class.active_students, key=lambda s: (s.first_name, s.last_name)
        )

    return render_template(
        "admin/results/index.html",
        classes=classes,
        terms=terms,
        school_class=school_class,
        term=term,
        subjects=subjects,
        entry_counts=entry_counts,
        students=students,
        class_id=class_id,
        term_id=term_id,
    )


@results_bp.route("/entry", methods=["GET", "POST"])
@login_required
def entry():
    if request.method == "POST" and not current_user.can_edit_academics:
        abort(403)
    classes = _classes()
    terms = _terms()
    current = Term.query.filter_by(current=True).first()

    if request.method == "POST":
        class_id = request.form.get("class_id", type=int)
        subject_id = request.form.get("subject_id", type=int)
        term_id = request.form.get("term_id", type=int)
    else:
        class_id = request.args.get("class_id", type=int)
        subject_id = request.args.get("subject_id", type=int)
        term_id = request.args.get("term_id", type=int) or (current.id if current else None)

    school_class = db.session.get(SchoolClass, class_id) if class_id else None
    subject = db.session.get(Subject, subject_id) if subject_id else None
    term = db.session.get(Term, term_id) if term_id else None

    if not (school_class and subject and term):
        flash("Select a class, subject and term to enter results.", "warning")
        return redirect(url_for("results.index"))

    students = sorted(
        school_class.active_students, key=lambda s: (s.first_name, s.last_name)
    )
    existing = {
        row.student_id: row
        for row in Result.query.filter_by(
            class_id=school_class.id, subject_id=subject.id, term_id=term.id
        ).all()
    }

    if request.method == "POST":
        saved = 0
        cleared = 0
        skipped = 0
        for student in students:
            class_raw = (request.form.get(f"class_{student.id}") or "").strip()
            exam_raw = (request.form.get(f"exam_{student.id}") or "").strip()
            result = existing.get(student.id)
            if not class_raw and not exam_raw:
                if result is not None:
                    db.session.delete(result)
                    cleared += 1
                continue
            try:
                class_score = float(class_raw or 0)
                exam_score = float(exam_raw or 0)
            except ValueError:
                skipped += 1
                continue
            if not (0 <= class_score <= 30 and 0 <= exam_score <= 70):
                skipped += 1
                continue
            if result is None:
                result = Result(
                    student_id=student.id,
                    class_id=school_class.id,
                    subject_id=subject.id,
                    term_id=term.id,
                    teacher_id=current_user.id,
                )
                db.session.add(result)
            result.teacher_id = current_user.id
            result.apply_scores(class_score, exam_score)
            saved += 1
        db.session.commit()
        message = f"Results saved for {subject.name} — {saved} learner(s) updated."
        if cleared:
            message += f" {cleared} learner result(s) cleared."
        if skipped:
            message += f" {skipped} row(s) skipped because scores were invalid."
        flash(message, "success" if not skipped else "warning")
        return redirect(
            url_for(
                "results.entry",
                class_id=school_class.id,
                subject_id=subject.id,
                term_id=term.id,
            )
        )

    return render_template(
        "admin/results/entry.html",
        classes=classes,
        terms=terms,
        school_class=school_class,
        subject=subject,
        subjects=_subjects_for_class(school_class),
        term=term,
        students=students,
        existing=existing,
        class_id=class_id,
        subject_id=subject_id,
        term_id=term_id,
    )


@results_bp.route("/entry/clear", methods=["POST"])
@login_required
def clear_entry():
    if not current_user.can_edit_academics:
        abort(403)

    class_id = request.form.get("class_id", type=int)
    subject_id = request.form.get("subject_id", type=int)
    term_id = request.form.get("term_id", type=int)
    school_class = db.session.get(SchoolClass, class_id) if class_id else None
    subject = db.session.get(Subject, subject_id) if subject_id else None
    term = db.session.get(Term, term_id) if term_id else None
    if not (school_class and subject and term):
        flash("Select a class, subject and term to clear results.", "warning")
        return redirect(url_for("results.index"))

    removed = Result.query.filter_by(
        class_id=school_class.id,
        subject_id=subject.id,
        term_id=term.id,
    ).delete(synchronize_session=False)
    db.session.commit()

    if removed:
        flash(
            f"Cleared {removed} entered result(s) for {subject.name} — "
            f"{school_class.name} — {term.label}.",
            "success",
        )
    else:
        flash(
            f"No entered results were found for {subject.name} — "
            f"{school_class.name} — {term.label}.",
            "info",
        )
    return redirect(
        url_for(
            "results.entry",
            class_id=school_class.id,
            subject_id=subject.id,
            term_id=term.id,
        )
    )


def _competition_ranks(scored):
    ranked = sorted(scored, key=lambda item: item[1], reverse=True)
    ranks = {}
    last_score = None
    last_rank = 0
    for position, (student_id, score) in enumerate(ranked, start=1):
        if last_score is None or score != last_score:
            last_rank = position
            last_score = score
        ranks[student_id] = last_rank
    return ranks


def _attendance_summary(student, term):
    counts = {"Present": 0, "Absent": 0, "Late": 0, "Excused": 0}
    if term.start_date and term.end_date:
        records = Attendance.query.filter(
            Attendance.student_id == student.id,
            Attendance.date >= term.start_date,
            Attendance.date <= term.end_date,
        ).all()
        for record in records:
            counts[record.status] = counts.get(record.status, 0) + 1
    total = sum(counts.values())
    attended = counts["Present"] + counts["Late"]
    rate = round((attended / total) * 100) if total else 0
    return {"counts": counts, "total": total, "rate": rate}


def _compiled_results(school_class, term, extra_students=None):
    subjects = _subjects_for_class(school_class)
    students = sorted(
        school_class.active_students, key=lambda s: (s.first_name, s.last_name)
    )
    known_ids = {student.id for student in students}
    for student in extra_students or []:
        if student and student.id not in known_ids:
            students.append(student)
            known_ids.add(student.id)
    students.sort(key=lambda s: (s.first_name, s.last_name))

    results = Result.query.filter_by(class_id=school_class.id, term_id=term.id).all()
    score_map = {(item.student_id, item.subject_id): item for item in results}

    student_ids = [student.id for student in students]
    invoices = {}
    if student_ids:
        invoices = {
            invoice.student_id: invoice
            for invoice in Invoice.query.filter(
                Invoice.term_id == term.id,
                Invoice.student_id.in_(student_ids),
            ).all()
        }
    fee_structure = FeeStructure.query.filter_by(
        class_id=school_class.id, term_id=term.id
    ).first()

    subject_positions = {}
    for subject in subjects:
        scored = [
            (student.id, score_map[(student.id, subject.id)].total)
            for student in students
            if (student.id, subject.id) in score_map
        ]
        for student_id, rank in _competition_ranks(scored).items():
            subject_positions[(student_id, subject.id)] = rank

    rows = []
    for student in students:
        scores = {
            subject.id: score_map.get((student.id, subject.id))
            for subject in subjects
        }
        recorded = [result for result in scores.values() if result is not None]
        total = round(sum(result.total for result in recorded), 2)
        average = round(total / len(recorded), 1) if recorded else 0
        attendance = _attendance_summary(student, term)
        invoice = invoices.get(student.id)
        if invoice:
            fees = {
                "billed": invoice.amount,
                "paid": invoice.amount_paid,
                "balance": invoice.balance,
                "status": invoice.status,
                "due_date": invoice.due_date,
                "invoiced": True,
            }
        elif fee_structure:
            fees = {
                "billed": fee_structure.total,
                "paid": 0,
                "balance": fee_structure.total,
                "status": "Not invoiced",
                "due_date": None,
                "invoiced": False,
            }
        else:
            fees = {
                "billed": None,
                "paid": 0,
                "balance": None,
                "status": "No fee record",
                "due_date": None,
                "invoiced": False,
            }
        rows.append(
            {
                "student": student,
                "scores": scores,
                "subject_positions": {
                    subject.id: subject_positions.get((student.id, subject.id))
                    for subject in subjects
                },
                "recorded": len(recorded),
                "total": total,
                "average": average,
                "position": None,
                "remark": (
                    _remark_for(average)
                    if recorded
                    else "No scores recorded for this term."
                ),
                "attendance": attendance["counts"],
                "attendance_total": attendance["total"],
                "attendance_rate": attendance["rate"],
                "fees": fees,
            }
        )

    ranked = [row for row in rows if row["average"] > 0]
    overall_ranks = _competition_ranks(
        [(row["student"].id, row["average"]) for row in ranked]
    )
    for row in ranked:
        row["position"] = overall_ranks.get(row["student"].id)

    return {
        "subjects": subjects,
        "students": students,
        "rows": rows,
        "by_student": {row["student"].id: row for row in rows},
        "class_size": len(ranked),
        "total_possible": len(subjects) * 100,
    }


def _selected_term():
    term_id = request.args.get("term_id", type=int)
    if term_id:
        return db.session.get(Term, term_id)
    return Term.query.filter_by(current=True).first()


def _next_term_after(term):
    if not term.end_date:
        return None
    return (
        Term.query.filter(Term.start_date.isnot(None), Term.start_date > term.end_date)
        .order_by(Term.start_date.asc())
        .first()
    )


def _report_logo():
    static_folder = current_app.static_folder
    if not static_folder:
        return None
    logo = Path(static_folder) / "img" / "logo.png"
    return logo if logo.exists() else None


def _download_docx(buffer, filename):
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
    )


@results_bp.route("/report/<int:student_id>")
@login_required
def report_card(student_id):
    student = db.get_or_404(Student, student_id)
    term = _selected_term()
    if not term:
        flash("No academic term has been set up yet.", "danger")
        return redirect(url_for("results.index"))

    compiled = _compiled_results(
        student.school_class, term, extra_students=[student]
    )
    row = compiled["by_student"].get(student.id)
    if row is None:
        abort(404)
    subject_rows = [
        {
            "subject": subject,
            "result": row["scores"].get(subject.id),
            "position": row["subject_positions"].get(subject.id),
        }
        for subject in compiled["subjects"]
    ]

    return render_template(
        "admin/results/report_card.html",
        student=student,
        term=term,
        results=[entry["result"] for entry in subject_rows if entry["result"]],
        subject_rows=subject_rows,
        total=row["total"],
        average=row["average"],
        position=row["position"],
        class_size=compiled["class_size"],
        attendance=row["attendance"],
        attendance_total=row["attendance_total"],
        remark=row["remark"],
        grade_scale=GRADE_SCALE,
        terms=_terms(),
    )


@results_bp.route("/report/<int:student_id>/word")
@login_required
def report_card_word(student_id):
    student = db.get_or_404(Student, student_id)
    term = _selected_term()
    if not term:
        flash("No academic term has been set up yet.", "danger")
        return redirect(url_for("results.index"))

    compiled = _compiled_results(
        student.school_class, term, extra_students=[student]
    )
    row = compiled["by_student"].get(student.id)
    if row is None:
        abort(404)

    buffer = build_terminal_report_docx(
        compiled,
        term=term,
        school=load_settings(),
        rows=[row],
        next_term=_next_term_after(term),
        logo_path=_report_logo(),
    )
    filename = f"{slugify(student.admission_no)}_terminal_report.docx"
    return _download_docx(buffer, filename)


@results_bp.route("/class/<int:class_id>")
@login_required
def class_report(class_id):
    school_class = db.get_or_404(SchoolClass, class_id)
    term = _selected_term()
    if not term:
        flash("No academic term has been set up yet.", "danger")
        return redirect(url_for("results.index"))

    compiled = _compiled_results(school_class, term)

    return render_template(
        "admin/results/class_report.html",
        school_class=school_class,
        term=term,
        subjects=compiled["subjects"],
        rows=compiled["rows"],
        terms=_terms(),
        class_id=class_id,
        term_id=request.args.get("term_id", type=int),
    )


@results_bp.route("/class/<int:class_id>/word")
@login_required
def class_report_word(class_id):
    school_class = db.get_or_404(SchoolClass, class_id)
    term = _selected_term()
    if not term:
        flash("No academic term has been set up yet.", "danger")
        return redirect(url_for("results.index"))

    compiled = _compiled_results(school_class, term)
    if not compiled["rows"]:
        flash("There are no active learners in this class.", "warning")
        return redirect(url_for("results.class_report", class_id=class_id))

    buffer = build_terminal_report_docx(
        compiled,
        term=term,
        school=load_settings(),
        next_term=_next_term_after(term),
        logo_path=_report_logo(),
    )
    filename = slugify(
        f"{school_class.name} {term.name} {term.academic_year} terminal reports"
    )
    return _download_docx(buffer, f"{filename}.docx")
