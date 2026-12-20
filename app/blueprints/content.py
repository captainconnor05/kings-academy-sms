from datetime import date

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.constants import ANNOUNCEMENT_CATEGORIES, APPLICATION_STATUSES, GALLERY_CATEGORIES
from app.decorators import manage_required, view_all_required
from app.extensions import db
from app.forms import AnnouncementForm, GalleryForm
from app.models import (
    AdmissionApplication,
    Announcement,
    ContactMessage,
    FeeStructure,
    GalleryImage,
    Invoice,
    SchoolClass,
    Student,
    Term,
)
from app.utils import now, slugify

content_bp = Blueprint("content", __name__, url_prefix="/admin")


def _unique_slug(title, exclude_id=None):
    base = slugify(title)
    candidate = base
    counter = 2
    while True:
        query = Announcement.query.filter_by(slug=candidate)
        if exclude_id:
            query = query.filter(Announcement.id != exclude_id)
        if not query.first():
            return candidate
        candidate = f"{base}-{counter}"
        counter += 1


@content_bp.route("/announcements")
@login_required
def announcements():
    page = request.args.get("page", 1, type=int)
    category = request.args.get("category", "").strip()
    search = request.args.get("q", "").strip()
    query = Announcement.query
    if category:
        query = query.filter(Announcement.category == category)
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(Announcement.title.ilike(like), Announcement.summary.ilike(like))
        )
    pagination = query.order_by(Announcement.created_at.desc()).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )
    return render_template(
        "admin/content/announcements.html",
        pagination=pagination,
        categories=ANNOUNCEMENT_CATEGORIES,
        category=category,
        search=search,
    )


@content_bp.route("/announcements/new", methods=["GET", "POST"])
@login_required
@manage_required
def announcement_create():
    form = AnnouncementForm()
    if form.validate_on_submit():
        announcement = Announcement(
            title=form.title.data.strip(),
            slug=_unique_slug(form.title.data),
            category=form.category.data,
            summary=(form.summary.data or "").strip() or None,
            body=form.body.data,
            image=(form.image.data or "").strip() or None,
            event_date=form.event_date.data,
            published=form.published.data,
            author_id=current_user.id,
        )
        db.session.add(announcement)
        db.session.commit()
        flash("Post published successfully.", "success")
        return redirect(url_for("content.announcements"))
    return render_template(
        "admin/content/announcement_form.html", form=form, post=None
    )


@content_bp.route("/announcements/<int:post_id>/edit", methods=["GET", "POST"])
@login_required
@manage_required
def announcement_edit(post_id):
    post = db.get_or_404(Announcement, post_id)
    form = AnnouncementForm(obj=post)
    if form.validate_on_submit():
        post.title = form.title.data.strip()
        post.slug = _unique_slug(form.title.data, exclude_id=post.id)
        post.category = form.category.data
        post.summary = (form.summary.data or "").strip() or None
        post.body = form.body.data
        post.image = (form.image.data or "").strip() or None
        post.event_date = form.event_date.data
        post.published = form.published.data
        db.session.commit()
        flash("Post updated.", "success")
        return redirect(url_for("content.announcements"))
    return render_template(
        "admin/content/announcement_form.html", form=form, post=post
    )


@content_bp.route("/announcements/<int:post_id>/delete", methods=["POST"])
@login_required
@manage_required
def announcement_delete(post_id):
    post = db.get_or_404(Announcement, post_id)
    db.session.delete(post)
    db.session.commit()
    flash("Post deleted.", "info")
    return redirect(url_for("content.announcements"))


@content_bp.route("/applications")
@login_required
@view_all_required
def applications():
    page = request.args.get("page", 1, type=int)
    status = request.args.get("status", "").strip()
    search = request.args.get("q", "").strip()
    query = AdmissionApplication.query
    if status:
        query = query.filter(AdmissionApplication.status == status)
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                AdmissionApplication.child_name.ilike(like),
                AdmissionApplication.guardian_name.ilike(like),
                AdmissionApplication.guardian_phone.ilike(like),
            )
        )
    pagination = query.order_by(AdmissionApplication.created_at.desc()).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )
    return render_template(
        "admin/content/applications.html",
        pagination=pagination,
        statuses=APPLICATION_STATUSES,
        status=status,
        search=search,
    )


@content_bp.route("/applications/<int:application_id>")
@login_required
@view_all_required
def application_detail(application_id):
    application = db.get_or_404(AdmissionApplication, application_id)
    classes = SchoolClass.query.order_by(SchoolClass.order_index).all()
    return render_template(
        "admin/content/application_detail.html",
        application=application,
        classes=classes,
        statuses=["Pending", "Approved", "Rejected"],
    )


@content_bp.route("/applications/<int:application_id>/status", methods=["POST"])
@login_required
@manage_required
def application_status(application_id):
    application = db.get_or_404(AdmissionApplication, application_id)
    status = request.form.get("status", "").strip()
    if status not in {"Pending", "Approved", "Rejected"}:
        flash("Invalid application status.", "danger")
        return redirect(url_for("content.application_detail", application_id=application.id))
    application.status = status
    application.notes = (request.form.get("notes") or "").strip() or None
    application.reviewed_at = now()
    db.session.commit()
    flash(f"Application marked as {status.lower()}.", "success")
    return redirect(url_for("content.application_detail", application_id=application.id))


@content_bp.route("/applications/<int:application_id>/enroll", methods=["POST"])
@login_required
@manage_required
def application_enroll(application_id):
    application = db.get_or_404(AdmissionApplication, application_id)
    if application.status == "Enrolled":
        flash("This applicant has already been enrolled.", "warning")
        return redirect(url_for("content.application_detail", application_id=application.id))

    class_id = request.form.get("class_id", type=int)
    school_class = db.session.get(SchoolClass, class_id) if class_id else None
    if not school_class:
        flash("Select a class before enrolling the applicant.", "danger")
        return redirect(url_for("content.application_detail", application_id=application.id))

    parts = application.child_name.strip().split()
    first_name = parts[0] if parts else application.child_name
    last_name = parts[-1] if len(parts) > 1 else "—"
    other_names = " ".join(parts[1:-1]) if len(parts) > 2 else None

    student = Student(
        admission_no=Student.next_admission_no(),
        first_name=first_name,
        last_name=last_name,
        other_names=other_names,
        gender=application.gender,
        date_of_birth=application.date_of_birth,
        class_id=school_class.id,
        guardian_name=application.guardian_name,
        guardian_phone=application.guardian_phone,
        guardian_email=application.guardian_email,
        status="Active",
        date_admitted=date.today(),
    )
    db.session.add(student)
    db.session.flush()

    current_term = Term.query.filter_by(current=True).first()
    if current_term:
        structure = FeeStructure.query.filter_by(
            class_id=school_class.id, term_id=current_term.id
        ).first()
        if structure:
            db.session.add(
                Invoice(
                    student_id=student.id,
                    term_id=current_term.id,
                    amount=structure.total,
                    due_date=current_term.start_date,
                )
            )

    application.status = "Enrolled"
    application.reviewed_at = now()
    db.session.commit()
    flash(
        f"{student.full_name} enrolled in {school_class.name} with admission number "
        f"{student.admission_no}.",
        "success",
    )
    return redirect(url_for("students.profile", student_id=student.id))


@content_bp.route("/messages")
@login_required
@view_all_required
def messages():
    page = request.args.get("page", 1, type=int)
    unread_only = request.args.get("unread") == "1"
    query = ContactMessage.query
    if unread_only:
        query = query.filter(ContactMessage.is_read.is_(False))
    pagination = query.order_by(ContactMessage.created_at.desc()).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )
    unread_count = ContactMessage.query.filter_by(is_read=False).count()
    return render_template(
        "admin/content/messages.html",
        pagination=pagination,
        unread_only=unread_only,
        unread_count=unread_count,
    )


@content_bp.route("/messages/<int:message_id>")
@login_required
@view_all_required
def message_detail(message_id):
    message = db.get_or_404(ContactMessage, message_id)
    if not message.is_read:
        message.is_read = True
        db.session.commit()
    return render_template("admin/content/message_detail.html", message=message)


@content_bp.route("/messages/<int:message_id>/delete", methods=["POST"])
@login_required
@manage_required
def message_delete(message_id):
    message = db.get_or_404(ContactMessage, message_id)
    db.session.delete(message)
    db.session.commit()
    flash("Message deleted.", "info")
    return redirect(url_for("content.messages"))


@content_bp.route("/messages/read-all", methods=["POST"])
@login_required
@manage_required
def messages_read_all():
    ContactMessage.query.filter_by(is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All messages marked as read.", "success")
    return redirect(url_for("content.messages"))


@content_bp.route("/gallery")
@login_required
@view_all_required
def gallery():
    images = GalleryImage.query.order_by(GalleryImage.order_index, GalleryImage.id).all()
    return render_template("admin/content/gallery.html", images=images)


@content_bp.route("/gallery/new", methods=["GET", "POST"])
@login_required
@manage_required
def gallery_create():
    form = GalleryForm()
    if form.validate_on_submit():
        image = GalleryImage(
            title=form.title.data.strip(),
            caption=(form.caption.data or "").strip() or None,
            category=form.category.data,
            image=form.image.data.strip(),
            order_index=form.order_index.data or 0,
        )
        db.session.add(image)
        db.session.commit()
        flash("Gallery image added.", "success")
        return redirect(url_for("content.gallery"))
    return render_template("admin/content/gallery_form.html", form=form, image=None)


@content_bp.route("/gallery/<int:image_id>/edit", methods=["GET", "POST"])
@login_required
@manage_required
def gallery_edit(image_id):
    image = db.get_or_404(GalleryImage, image_id)
    form = GalleryForm(obj=image)
    if form.validate_on_submit():
        image.title = form.title.data.strip()
        image.caption = (form.caption.data or "").strip() or None
        image.category = form.category.data
        image.image = form.image.data.strip()
        image.order_index = form.order_index.data or 0
        db.session.commit()
        flash("Gallery image updated.", "success")
        return redirect(url_for("content.gallery"))
    return render_template("admin/content/gallery_form.html", form=form, image=image)


@content_bp.route("/gallery/<int:image_id>/delete", methods=["POST"])
@login_required
@manage_required
def gallery_delete(image_id):
    image = db.get_or_404(GalleryImage, image_id)
    db.session.delete(image)
    db.session.commit()
    flash("Gallery image deleted.", "info")
    return redirect(url_for("content.gallery"))
