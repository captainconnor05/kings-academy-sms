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
from flask_login import login_required
from sqlalchemy import or_

from app.constants import STAFF_POSITIONS
from app.decorators import manage_required
from app.extensions import db
from app.forms import StaffForm
from app.models import Staff, User

staff_bp = Blueprint("staff", __name__, url_prefix="/admin/staff")


def _next_staff_no():
    sequence = Staff.query.count() + 1
    while Staff.query.filter_by(staff_no=f"KA/STF/{sequence:04d}").first():
        sequence += 1
    return f"KA/STF/{sequence:04d}"


@staff_bp.route("/")
@login_required
def index():
    page = request.args.get("page", 1, type=int)
    search = request.args.get("q", "").strip()
    position = request.args.get("position", "").strip()
    active = request.args.get("active", "1").strip()

    query = Staff.query
    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                Staff.first_name.ilike(like),
                Staff.last_name.ilike(like),
                Staff.email.ilike(like),
                Staff.staff_no.ilike(like),
            )
        )
    if position:
        query = query.filter(Staff.position == position)
    if active in {"0", "1"}:
        query = query.filter(Staff.active.is_(active == "1"))

    pagination = query.order_by(Staff.first_name, Staff.last_name).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )
    return render_template(
        "admin/staff/index.html",
        pagination=pagination,
        positions=STAFF_POSITIONS,
        search=search,
        position=position,
        active=active,
    )


@staff_bp.route("/new", methods=["GET", "POST"])
@login_required
@manage_required
def create():
    form = StaffForm()
    if form.validate_on_submit():
        email = (form.email.data or "").strip().lower() or None
        if form.enable_portal.data and not email:
            flash("An email address is required to create a portal login.", "danger")
            return render_template("admin/staff/form.html", form=form, member=None)

        member = Staff(
            staff_no=_next_staff_no(),
            first_name=form.first_name.data.strip(),
            last_name=form.last_name.data.strip(),
            gender=form.gender.data or None,
            phone=(form.phone.data or "").strip() or None,
            email=email,
            position=form.position.data,
            qualification=(form.qualification.data or "").strip() or None,
            date_joined=form.date_joined.data or date.today(),
            active=form.active.data,
        )

        temporary_password = None
        if form.enable_portal.data:
            if User.query.filter_by(email=email).first():
                flash("A portal account with that email already exists.", "danger")
                return render_template("admin/staff/form.html", form=form, member=None)
            temporary_password = form.portal_password.data or "Staff@123"
            user = User(
                name=member.full_name,
                email=email,
                role=(form.portal_role.data or "teacher").strip().lower(),
            )
            user.set_password(temporary_password)
            member.user = user

        db.session.add(member)
        db.session.commit()
        flash(f"{member.full_name} has been added to staff.", "success")
        if temporary_password:
            flash(
                f"Portal login created for {email}. Temporary password: {temporary_password}",
                "info",
            )
        return redirect(url_for("staff.index"))
    return render_template("admin/staff/form.html", form=form, member=None)


@staff_bp.route("/<int:staff_id>/edit", methods=["GET", "POST"])
@login_required
@manage_required
def edit(staff_id):
    member = db.get_or_404(Staff, staff_id)
    form = StaffForm(obj=member)
    if request.method == "GET":
        form.enable_portal.data = member.user is not None
        form.portal_role.data = (
            (member.user.role or "teacher").strip().lower()
            if member.user
            else "teacher"
        )

    if form.validate_on_submit():
        member.first_name = form.first_name.data.strip()
        member.last_name = form.last_name.data.strip()
        member.gender = form.gender.data or None
        member.phone = (form.phone.data or "").strip() or None
        member.email = (form.email.data or "").strip().lower() or None
        member.position = form.position.data
        member.qualification = (form.qualification.data or "").strip() or None
        member.date_joined = form.date_joined.data
        member.active = form.active.data

        if member.user:
            if not member.email:
                flash(
                    "This staff member has a portal login. Add an email address before saving.",
                    "danger",
                )
                return render_template("admin/staff/form.html", form=form, member=member)
            existing_user = User.query.filter(
                User.email == member.email, User.id != member.user.id
            ).first()
            if existing_user:
                flash(
                    "Another portal account already uses that email address.", "danger"
                )
                return render_template("admin/staff/form.html", form=form, member=member)
            member.user.name = member.full_name
            member.user.email = member.email
            member.user.role = (form.portal_role.data or "teacher").strip().lower()
            member.user.active = member.active
            if form.portal_password.data:
                member.user.set_password(form.portal_password.data)
                flash("Portal password has been reset.", "info")
        elif form.enable_portal.data:
            if not member.email:
                flash("Add an email address before creating a portal login.", "danger")
                return render_template("admin/staff/form.html", form=form, member=member)
            if User.query.filter_by(email=member.email).first():
                flash("A portal account with that email already exists.", "danger")
                return render_template("admin/staff/form.html", form=form, member=member)
            password = form.portal_password.data or "Staff@123"
            user = User(
                name=member.full_name,
                email=member.email,
                role=(form.portal_role.data or "teacher").strip().lower(),
            )
            user.set_password(password)
            member.user = user
            flash(f"Portal login created. Temporary password: {password}", "info")

        db.session.commit()
        flash("Staff record updated.", "success")
        return redirect(url_for("staff.index"))
    return render_template("admin/staff/form.html", form=form, member=member)


@staff_bp.route("/<int:staff_id>/toggle", methods=["POST"])
@login_required
@manage_required
def toggle(staff_id):
    member = db.get_or_404(Staff, staff_id)
    member.active = not member.active
    if member.user:
        member.user.active = member.active
    db.session.commit()
    state = "activated" if member.active else "deactivated"
    flash(f"{member.full_name} has been {state}.", "info")
    return redirect(url_for("staff.index"))
