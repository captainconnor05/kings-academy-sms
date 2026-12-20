from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import login_required

from app.constants import LEVELS
from app.decorators import manage_required
from app.extensions import db
from app.forms import ClassForm, SubjectForm, TermForm
from app.models import FeeStructure, Invoice, Result, SchoolClass, Staff, Subject, Term

academics_bp = Blueprint("academics", __name__, url_prefix="/admin")


def _teacher_choices():
    choices = [(0, "Unassigned")]
    for member in Staff.query.filter_by(active=True).order_by(Staff.first_name).all():
        choices.append((member.id, f"{member.full_name} — {member.position}"))
    return choices


@academics_bp.route("/classes")
@login_required
def classes():
    items = SchoolClass.query.order_by(SchoolClass.order_index, SchoolClass.name).all()
    return render_template("admin/academics/classes.html", classes=items)


@academics_bp.route("/classes/new", methods=["GET", "POST"])
@login_required
@manage_required
def class_create():
    form = ClassForm()
    form.class_teacher_id.choices = _teacher_choices()
    if form.validate_on_submit():
        if SchoolClass.query.filter_by(name=form.name.data.strip()).first():
            flash("A class with that name already exists.", "danger")
        else:
            school_class = SchoolClass(
                name=form.name.data.strip(),
                level=form.level.data,
                capacity=form.capacity.data or 30,
                order_index=form.order_index.data or 0,
                class_teacher_id=form.class_teacher_id.data or None,
            )
            db.session.add(school_class)
            db.session.commit()
            flash(f"{school_class.name} has been created.", "success")
            return redirect(url_for("academics.classes"))
    return render_template("admin/academics/class_form.html", form=form, school_class=None)


@academics_bp.route("/classes/<int:class_id>/edit", methods=["GET", "POST"])
@login_required
@manage_required
def class_edit(class_id):
    school_class = db.get_or_404(SchoolClass, class_id)
    form = ClassForm(obj=school_class)
    form.class_teacher_id.choices = _teacher_choices()
    if form.validate_on_submit():
        duplicate = SchoolClass.query.filter(
            SchoolClass.name == form.name.data.strip(), SchoolClass.id != school_class.id
        ).first()
        if duplicate:
            flash("A class with that name already exists.", "danger")
        else:
            school_class.name = form.name.data.strip()
            school_class.level = form.level.data
            school_class.capacity = form.capacity.data or 30
            school_class.order_index = form.order_index.data or 0
            school_class.class_teacher_id = form.class_teacher_id.data or None
            db.session.commit()
            flash("Class updated.", "success")
            return redirect(url_for("academics.classes"))
    return render_template(
        "admin/academics/class_form.html", form=form, school_class=school_class
    )


@academics_bp.route("/classes/<int:class_id>/delete", methods=["POST"])
@login_required
@manage_required
def class_delete(class_id):
    school_class = db.get_or_404(SchoolClass, class_id)
    if school_class.students:
        flash(
            "This class still has students assigned. Move them to another class first.",
            "danger",
        )
    else:
        db.session.delete(school_class)
        db.session.commit()
        flash("Class deleted.", "info")
    return redirect(url_for("academics.classes"))


@academics_bp.route("/subjects")
@login_required
def subjects():
    items = Subject.query.order_by(Subject.level, Subject.name).all()
    grouped = {level: [s for s in items if s.level == level] for level in LEVELS}
    return render_template(
        "admin/academics/subjects.html", grouped=grouped, total=len(items)
    )


@academics_bp.route("/subjects/new", methods=["GET", "POST"])
@login_required
@manage_required
def subject_create():
    form = SubjectForm()
    if form.validate_on_submit():
        code = form.code.data.strip().upper()
        if Subject.query.filter_by(code=code).first():
            flash("A subject with that code already exists.", "danger")
        else:
            subject = Subject(
                name=form.name.data.strip(),
                code=code,
                level=form.level.data,
                active=form.active.data,
            )
            db.session.add(subject)
            db.session.commit()
            flash(f"{subject.name} has been added.", "success")
            return redirect(url_for("academics.subjects"))
    return render_template("admin/academics/subject_form.html", form=form, subject=None)


@academics_bp.route("/subjects/<int:subject_id>/edit", methods=["GET", "POST"])
@login_required
@manage_required
def subject_edit(subject_id):
    subject = db.get_or_404(Subject, subject_id)
    form = SubjectForm(obj=subject)
    if form.validate_on_submit():
        code = form.code.data.strip().upper()
        duplicate = Subject.query.filter(
            Subject.code == code, Subject.id != subject.id
        ).first()
        if duplicate:
            flash("A subject with that code already exists.", "danger")
        else:
            subject.name = form.name.data.strip()
            subject.code = code
            subject.level = form.level.data
            subject.active = form.active.data
            db.session.commit()
            flash("Subject updated.", "success")
            return redirect(url_for("academics.subjects"))
    return render_template(
        "admin/academics/subject_form.html", form=form, subject=subject
    )


@academics_bp.route("/subjects/<int:subject_id>/delete", methods=["POST"])
@login_required
@manage_required
def subject_delete(subject_id):
    subject = db.get_or_404(Subject, subject_id)
    if subject.results:
        flash("This subject has recorded results and cannot be deleted.", "danger")
    else:
        db.session.delete(subject)
        db.session.commit()
        flash("Subject deleted.", "info")
    return redirect(url_for("academics.subjects"))


@academics_bp.route("/terms")
@login_required
def terms():
    items = Term.query.order_by(Term.academic_year.desc(), Term.name).all()
    return render_template("admin/academics/terms.html", terms=items)


@academics_bp.route("/terms/new", methods=["GET", "POST"])
@login_required
@manage_required
def term_create():
    form = TermForm()
    if form.validate_on_submit():
        duplicate = Term.query.filter_by(
            name=form.name.data.strip(), academic_year=form.academic_year.data.strip()
        ).first()
        if duplicate:
            flash("That term already exists for the academic year.", "danger")
        else:
            term = Term(
                name=form.name.data.strip(),
                academic_year=form.academic_year.data.strip(),
                start_date=form.start_date.data,
                end_date=form.end_date.data,
                current=False,
            )
            db.session.add(term)
            db.session.flush()
            if form.current.data:
                Term.query.update({"current": False})
                term.current = True
            db.session.commit()
            flash("Term created.", "success")
            return redirect(url_for("academics.terms"))
    return render_template("admin/academics/term_form.html", form=form, term=None)


@academics_bp.route("/terms/<int:term_id>/edit", methods=["GET", "POST"])
@login_required
@manage_required
def term_edit(term_id):
    term = db.get_or_404(Term, term_id)
    form = TermForm(obj=term)
    if form.validate_on_submit():
        duplicate = Term.query.filter(
            Term.name == form.name.data.strip(),
            Term.academic_year == form.academic_year.data.strip(),
            Term.id != term.id,
        ).first()
        if duplicate:
            flash("That term already exists for the academic year.", "danger")
        else:
            term.name = form.name.data.strip()
            term.academic_year = form.academic_year.data.strip()
            term.start_date = form.start_date.data
            term.end_date = form.end_date.data
            if form.current.data and not term.current:
                Term.query.update({"current": False})
                term.current = True
            db.session.commit()
            flash("Term updated.", "success")
            return redirect(url_for("academics.terms"))
    return render_template("admin/academics/term_form.html", form=form, term=term)


@academics_bp.route("/terms/<int:term_id>/current", methods=["POST"])
@login_required
@manage_required
def term_set_current(term_id):
    term = db.get_or_404(Term, term_id)
    Term.query.update({"current": False})
    term.current = True
    db.session.commit()
    flash(f"{term.label} is now the current term.", "success")
    return redirect(url_for("academics.terms"))


@academics_bp.route("/terms/<int:term_id>/delete", methods=["POST"])
@login_required
@manage_required
def term_delete(term_id):
    term = db.get_or_404(Term, term_id)
    if term.results or term.invoices or term.fee_structures:
        flash("This term has linked records and cannot be deleted.", "danger")
    else:
        db.session.delete(term)
        db.session.commit()
        flash("Term deleted.", "info")
    return redirect(url_for("academics.terms"))

