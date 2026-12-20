from datetime import date, timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import case, func

from app.constants import LEVELS
from app.decorators import admin_required, view_all_required
from app.extensions import db
from app.forms import SchoolSettingsForm
from app.models import (
    AdmissionApplication,
    Announcement,
    Attendance,
    ContactMessage,
    FeeItem,
    FeeStructure,
    GalleryImage,
    Invoice,
    Payment,
    Result,
    SchoolClass,
    Staff,
    Student,
    Term,
)
from app.site_settings import load_settings, reset_settings, save_settings

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@admin_bp.route("/dashboard")
@login_required
def dashboard():
    current_term = Term.query.filter_by(current=True).first()

    stats = {
        "students": Student.query.filter_by(status="Active").count(),
        "staff": Staff.query.filter_by(active=True).count(),
        "classes": SchoolClass.query.count(),
        "pending_applications": AdmissionApplication.query.filter_by(status="Pending").count(),
        "unread_messages": ContactMessage.query.filter_by(is_read=False).count(),
    }

    fee_summary = {"billed": 0, "collected": 0, "outstanding": 0}
    if current_term:
        billed = (
            db.session.query(func.coalesce(func.sum(Invoice.amount), 0))
            .filter(Invoice.term_id == current_term.id)
            .scalar()
        )
        collected = (
            db.session.query(func.coalesce(func.sum(Payment.amount), 0))
            .join(Invoice, Payment.invoice_id == Invoice.id)
            .filter(Invoice.term_id == current_term.id)
            .scalar()
        )
        fee_summary = {
            "billed": float(billed or 0),
            "collected": float(collected or 0),
            "outstanding": float((billed or 0) - (collected or 0)),
        }

    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    payments = Payment.query.all()
    fee_summary.update(
        {
            "today": round(
                sum(p.amount for p in payments if p.paid_on == today), 2
            ),
            "week": round(
                sum(
                    p.amount
                    for p in payments
                    if p.paid_on and p.paid_on >= week_start
                ),
                2,
            ),
            "month": round(
                sum(
                    p.amount
                    for p in payments
                    if p.paid_on and p.paid_on >= month_start
                ),
                2,
            ),
        }
    )

    level_counts = {level: 0 for level in LEVELS}
    for school_class in SchoolClass.query.all():
        level_counts[school_class.level] = level_counts.get(school_class.level, 0) + school_class.student_count

    trend_rows = (
        db.session.query(
            Attendance.date,
            func.count(Attendance.id),
            func.sum(case((Attendance.status == "Present", 1), else_=0)),
        )
        .group_by(Attendance.date)
        .order_by(Attendance.date.desc())
        .limit(7)
        .all()
    )
    trend_rows = list(reversed(trend_rows))
    attendance_labels = [row[0].strftime("%d %b") for row in trend_rows]
    attendance_values = [
        round((float(row[2] or 0) / row[1]) * 100, 1) if row[1] else 0 for row in trend_rows
    ]

    recent_students = Student.query.order_by(Student.created_at.desc()).limit(5).all()
    recent_applications = (
        AdmissionApplication.query.order_by(AdmissionApplication.created_at.desc()).limit(5).all()
    )
    latest_posts = (
        Announcement.query.order_by(Announcement.created_at.desc()).limit(4).all()
    )

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        fee_summary=fee_summary,
        current_term=current_term,
        level_counts=level_counts,
        level_labels=list(level_counts.keys()),
        level_values=list(level_counts.values()),
        attendance_labels=attendance_labels,
        attendance_values=attendance_values,
        recent_students=recent_students,
        recent_applications=recent_applications,
        latest_posts=latest_posts,
    )


def _record_counts():
    return {
        "students": Student.query.count(),
        "attendance": Attendance.query.count(),
        "results": Result.query.count(),
        "invoices": Invoice.query.count(),
        "payments": Payment.query.count(),
        "fee_structures": FeeStructure.query.count(),
        "announcements": Announcement.query.count(),
        "applications": AdmissionApplication.query.count(),
        "messages": ContactMessage.query.count(),
        "gallery": GalleryImage.query.count(),
    }


@admin_bp.route("/settings", methods=["GET", "POST"])
@login_required
@view_all_required
def settings():
    if request.method == "POST" and not current_user.can_manage:
        abort(403)
    current = load_settings()
    form = SchoolSettingsForm(data=current)
    if form.validate_on_submit():
        save_settings(
            {
                "name": form.name.data,
                "short_name": form.short_name.data,
                "tagline": form.tagline.data,
                "motto": form.motto.data,
                "email": form.email.data,
                "phone": form.phone.data,
                "phone_alt": form.phone_alt.data,
                "address": form.address.data,
                "working_hours": form.working_hours.data,
                "currency": form.currency.data,
            }
        )
        flash("School settings saved across the website and portal.", "success")
        return redirect(url_for("admin.settings"))
    return render_template(
        "admin/settings.html", form=form, settings=current, counts=_record_counts()
    )


@admin_bp.route("/settings/clear/<target>", methods=["POST"])
@login_required
@admin_required
def clear_data(target):
    if target == "settings":
        reset_settings()
        flash("School settings restored to the defaults in config.", "info")
    elif target == "demo":
        from app.seed import seed_database

        seed_database(reset=True)
        flash(
            "Demo data restored. All previous records were replaced with fresh demo data.",
            "success",
        )
    elif target == "students":
        Payment.query.delete()
        Invoice.query.delete()
        Result.query.delete()
        Attendance.query.delete()
        count = Student.query.delete()
        db.session.commit()
        flash(
            f"Removed {count} learner record(s) along with their attendance, results, "
            "invoices and payments.",
            "info",
        )
    elif target == "attendance":
        count = Attendance.query.delete()
        db.session.commit()
        flash(f"Removed {count} attendance record(s).", "info")
    elif target == "results":
        count = Result.query.delete()
        db.session.commit()
        flash(f"Removed {count} result record(s).", "info")
    elif target == "fees":
        payments = Payment.query.delete()
        invoices = Invoice.query.delete()
        FeeItem.query.delete()
        structures = FeeStructure.query.delete()
        db.session.commit()
        flash(
            f"Removed {invoices} invoice(s), {payments} payment(s) and "
            f"{structures} fee structure(s).",
            "info",
        )
    elif target == "content":
        messages = ContactMessage.query.delete()
        gallery = GalleryImage.query.delete()
        announcements = Announcement.query.delete()
        applications = AdmissionApplication.query.delete()
        db.session.commit()
        flash(
            f"Removed {announcements} announcement(s), {applications} application(s), "
            f"{messages} message(s) and {gallery} gallery image(s).",
            "info",
        )
    elif target == "all-records":
        Payment.query.delete()
        Invoice.query.delete()
        Result.query.delete()
        Attendance.query.delete()
        Student.query.delete()
        FeeItem.query.delete()
        FeeStructure.query.delete()
        ContactMessage.query.delete()
        GalleryImage.query.delete()
        Announcement.query.delete()
        AdmissionApplication.query.delete()
        db.session.commit()
        flash(
            "All learner, academic, finance and communication records were cleared. "
            "Classes, subjects, terms, staff and accounts were kept.",
            "info",
        )
    else:
        flash("Unknown action.", "danger")
    return redirect(url_for("admin.settings"))
