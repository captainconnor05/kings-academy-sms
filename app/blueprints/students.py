import csv
import io
from datetime import date

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import login_required
from sqlalchemy import or_

from app.decorators import manage_required, view_all_required
from app.extensions import db
from app.forms import PaymentForm, StudentForm
from app.models import Attendance, SchoolClass, Student

students_bp = Blueprint("students", __name__, url_prefix="/admin/students")


def _class_choices():
    return [
        (school_class.id, school_class.name)
        for school_class in SchoolClass.query.order_by(SchoolClass.order_index).all()
    ]


def _filtered_query():
    query = Student.query
    search = request.args.get("q", "").strip()
    class_id = request.args.get("class_id", type=int)
    status = request.args.get("status", "").strip()

    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                Student.first_name.ilike(like),
                Student.last_name.ilike(like),
                Student.other_names.ilike(like),
                Student.admission_no.ilike(like),
            )
        )
    if class_id:
        query = query.filter(Student.class_id == class_id)
    if status:
        query = query.filter(Student.status == status)
    return query


@students_bp.route("/")
@login_required
def index():
    page = request.args.get("page", 1, type=int)
    pagination = _filtered_query().order_by(Student.first_name, Student.last_name).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )
    return render_template(
        "admin/students/index.html",
        pagination=pagination,
        classes=_class_choices(),
        search=request.args.get("q", ""),
        class_id=request.args.get("class_id", type=int),
        status=request.args.get("status", ""),
    )


@students_bp.route("/export")
@login_required
@view_all_required
def export():
    students = _filtered_query().order_by(Student.first_name).all()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "Admission No",
            "First Name",
            "Surname",
            "Other Names",
            "Gender",
            "Date of Birth",
            "Class",
            "Guardian",
            "Guardian Phone",
            "Status",
        ]
    )
    for student in students:
        writer.writerow(
            [
                student.admission_no,
                student.first_name,
                student.last_name,
                student.other_names or "",
                student.gender or "",
                student.date_of_birth.isoformat() if student.date_of_birth else "",
                student.school_class.name if student.school_class else "",
                student.guardian_name or "",
                student.guardian_phone or "",
                student.status,
            ]
        )
    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=students.csv"},
    )


@students_bp.route("/new", methods=["GET", "POST"])
@login_required
@manage_required
def create():
    form = StudentForm()
    form.class_id.choices = _class_choices()
    if form.validate_on_submit():
        student = Student(
            admission_no=Student.next_admission_no(),
            first_name=form.first_name.data.strip(),
            last_name=form.last_name.data.strip(),
            other_names=(form.other_names.data or "").strip() or None,
            gender=form.gender.data,
            date_of_birth=form.date_of_birth.data,
            class_id=form.class_id.data,
            guardian_name=(form.guardian_name.data or "").strip() or None,
            guardian_phone=(form.guardian_phone.data or "").strip() or None,
            guardian_email=(form.guardian_email.data or "").strip().lower() or None,
            address=form.address.data,
            status=form.status.data,
            date_admitted=form.date_admitted.data or date.today(),
        )
        db.session.add(student)
        db.session.commit()
        flash(f"{student.full_name} has been enrolled successfully.", "success")
        return redirect(url_for("students.profile", student_id=student.id))
    return render_template("admin/students/form.html", form=form, student=None)


@students_bp.route("/<int:student_id>")
@login_required
def profile(student_id):
    student = db.get_or_404(Student, student_id)
    attendance = {
        status: Attendance.query.filter_by(student_id=student.id, status=status).count()
        for status in ["Present", "Absent", "Late", "Excused"]
    }
    results = sorted(
        student.results,
        key=lambda item: (item.term.academic_year, item.term.name, item.subject.name),
    )
    return render_template(
        "admin/students/profile.html",
        student=student,
        attendance=attendance,
        results=results,
        invoices=sorted(student.invoices, key=lambda item: item.created_at, reverse=True),
        payment_form=PaymentForm(),
    )


@students_bp.route("/<int:student_id>/edit", methods=["GET", "POST"])
@login_required
@manage_required
def edit(student_id):
    student = db.get_or_404(Student, student_id)
    form = StudentForm(obj=student)
    form.class_id.choices = _class_choices()
    if form.validate_on_submit():
        student.first_name = form.first_name.data.strip()
        student.last_name = form.last_name.data.strip()
        student.other_names = (form.other_names.data or "").strip() or None
        student.gender = form.gender.data
        student.date_of_birth = form.date_of_birth.data
        student.class_id = form.class_id.data
        student.guardian_name = (form.guardian_name.data or "").strip() or None
        student.guardian_phone = (form.guardian_phone.data or "").strip() or None
        student.guardian_email = (form.guardian_email.data or "").strip().lower() or None
        student.address = form.address.data
        student.status = form.status.data
        student.date_admitted = form.date_admitted.data
        db.session.commit()
        flash("Student record updated.", "success")
        return redirect(url_for("students.profile", student_id=student.id))
    return render_template("admin/students/form.html", form=form, student=student)


@students_bp.route("/<int:student_id>/delete", methods=["POST"])
@login_required
@manage_required
def delete(student_id):
    student = db.get_or_404(Student, student_id)
    name = student.full_name
    db.session.delete(student)
    db.session.commit()
    flash(f"{name} and all related records have been deleted.", "info")
    return redirect(url_for("students.index"))
