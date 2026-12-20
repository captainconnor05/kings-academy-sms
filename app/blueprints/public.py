from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy import or_

from app.constants import LEVELS
from app.extensions import db
from app.forms import ApplicationForm, ContactForm
from app.models import (
    Announcement,
    ContactMessage,
    FeeStructure,
    GalleryImage,
    SchoolClass,
    Staff,
    Student,
    Subject,
)

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def index():
    stats = {
        "students": Student.query.filter_by(status="Active").count(),
        "staff": Staff.query.filter_by(active=True).count(),
        "classes": SchoolClass.query.count(),
        "subjects": Subject.query.filter_by(active=True).count(),
    }
    latest_news = (
        Announcement.query.filter_by(published=True)
        .order_by(Announcement.created_at.desc())
        .limit(3)
        .all()
    )
    upcoming_events = (
        Announcement.query.filter(
            Announcement.published.is_(True),
            Announcement.category == "Event",
            Announcement.event_date.isnot(None),
            Announcement.event_date >= date.today(),
        )
        .order_by(Announcement.event_date.asc())
        .limit(3)
        .all()
    )
    gallery = GalleryImage.query.order_by(GalleryImage.order_index).limit(6).all()
    return render_template(
        "public/index.html",
        stats=stats,
        latest_news=latest_news,
        upcoming_events=upcoming_events,
        gallery=gallery,
    )


@public_bp.route("/about")
def about():
    leadership = (
        Staff.query.filter(Staff.active.is_(True))
        .filter(or_(Staff.position.in_(["Headmaster", "Assistant Head", "Administrator"])))
        .order_by(Staff.id)
        .all()
    )
    return render_template("public/about.html", leadership=leadership)


@public_bp.route("/academics")
def academics():
    subjects_by_level = {
        level: Subject.query.filter_by(level=level, active=True)
        .order_by(Subject.name)
        .all()
        for level in LEVELS
    }
    classes = SchoolClass.query.order_by(SchoolClass.order_index).all()
    return render_template(
        "public/academics.html",
        subjects_by_level=subjects_by_level,
        classes=classes,
    )


@public_bp.route("/admissions")
def admissions():
    current_term = None
    try:
        from app.models import Term

        current_term = Term.query.filter_by(current=True).first()
    except Exception:
        current_term = None

    structures = []
    if current_term:
        structures = (
            FeeStructure.query.filter_by(term_id=current_term.id)
            .join(SchoolClass)
            .order_by(SchoolClass.order_index)
            .all()
        )
    form = ApplicationForm()
    return render_template(
        "public/admissions.html",
        structures=structures,
        current_term=current_term,
        form=form,
    )


@public_bp.route("/admissions/apply", methods=["POST"])
def apply():
    form = ApplicationForm()
    if form.validate_on_submit():
        from app.models import AdmissionApplication

        application = AdmissionApplication(
            child_name=form.child_name.data.strip(),
            date_of_birth=form.date_of_birth.data,
            gender=form.gender.data or None,
            level_applied=form.level_applied.data,
            guardian_name=form.guardian_name.data.strip(),
            guardian_phone=form.guardian_phone.data.strip(),
            guardian_email=(form.guardian_email.data or "").strip().lower() or None,
            message=form.message.data,
            status="Pending",
        )
        db.session.add(application)
        db.session.commit()
        flash(
            "Your application has been received. Our admissions team will contact you shortly.",
            "success",
        )
        return redirect(url_for("public.admissions"))

    for errors in form.errors.values():
        for error in errors:
            flash(error, "danger")
    return redirect(url_for("public.admissions") + "#apply")


@public_bp.route("/news")
def news():
    page = request.args.get("page", 1, type=int)
    category = request.args.get("category", "").strip()
    query = Announcement.query.filter_by(published=True)
    if category:
        query = query.filter(Announcement.category == category)
    pagination = query.order_by(Announcement.created_at.desc()).paginate(
        page=page, per_page=6, error_out=False
    )
    return render_template(
        "public/news.html",
        pagination=pagination,
        category=category,
        categories=["News", "Event", "Announcement"],
    )


@public_bp.route("/news/<slug>")
def news_detail(slug):
    post = Announcement.query.filter_by(slug=slug, published=True).first_or_404()
    related = (
        Announcement.query.filter(
            Announcement.published.is_(True),
            Announcement.id != post.id,
            Announcement.category == post.category,
        )
        .order_by(Announcement.created_at.desc())
        .limit(3)
        .all()
    )
    return render_template("public/news_detail.html", post=post, related=related)


@public_bp.route("/gallery")
def gallery():
    images = GalleryImage.query.order_by(GalleryImage.order_index, GalleryImage.id).all()
    categories = sorted({image.category for image in images if image.category})
    return render_template("public/gallery.html", images=images, categories=categories)


@public_bp.route("/contact", methods=["GET", "POST"])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        message = ContactMessage(
            name=form.name.data.strip(),
            email=form.email.data.strip().lower(),
            phone=(form.phone.data or "").strip() or None,
            subject=form.subject.data.strip(),
            message=form.message.data.strip(),
        )
        db.session.add(message)
        db.session.commit()
        flash("Thank you for reaching out. We will respond as soon as possible.", "success")
        return redirect(url_for("public.contact"))
    return render_template("public/contact.html", form=form)


