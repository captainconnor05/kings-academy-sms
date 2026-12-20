from collections import defaultdict
from datetime import date, timedelta

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.decorators import manage_required, view_all_required
from app.extensions import db
from app.forms import FeeStructureForm, InvoiceGenerateForm, PaymentForm
from app.models import (
    FeeItem,
    FeeStructure,
    Invoice,
    Payment,
    SchoolClass,
    Student,
    Term,
)

fees_bp = Blueprint("fees", __name__, url_prefix="/admin/fees")


def _class_choices():
    return [
        (school_class.id, school_class.name)
        for school_class in SchoolClass.query.order_by(SchoolClass.order_index).all()
    ]


def _term_choices():
    return [
        (term.id, term.label)
        for term in Term.query.order_by(Term.academic_year.desc(), Term.name).all()
    ]


def _parse_extra_charges():
    names = request.form.getlist("extra_name")
    amounts = request.form.getlist("extra_amount")
    rows = []
    items = []
    errors = []
    for index, (name, amount_raw) in enumerate(zip(names, amounts)):
        name = (name or "").strip()
        amount_raw = (amount_raw or "").strip()
        if not name and not amount_raw:
            continue
        rows.append({"name": name, "amount": amount_raw})
        if not name:
            errors.append("Every extra charge needs a name.")
            continue
        try:
            amount = float(amount_raw or 0)
        except ValueError:
            errors.append(f"Enter a valid amount for the {name} charge.")
            continue
        if amount < 0:
            errors.append(f"The {name} charge cannot be negative.")
            continue
        items.append(
            {"name": name, "amount": round(amount, 2), "order_index": index}
        )
    return items, rows, errors


@fees_bp.route("/structures")
@login_required
@view_all_required
def structures():
    terms = Term.query.order_by(Term.academic_year.desc(), Term.name).all()
    term_id = request.args.get("term_id", type=int)
    current = Term.query.filter_by(current=True).first()
    if not term_id and current:
        term_id = current.id
    term = db.session.get(Term, term_id) if term_id else None

    query = FeeStructure.query
    if term:
        query = query.filter(FeeStructure.term_id == term.id)
    items = query.join(SchoolClass).order_by(SchoolClass.order_index).all()

    return render_template(
        "admin/fees/structures.html", structures=items, terms=terms, term=term, term_id=term_id
    )


@fees_bp.route("/structures/new", methods=["GET", "POST"])
@login_required
@manage_required
def structure_create():
    form = FeeStructureForm()
    form.class_id.choices = _class_choices()
    form.term_id.choices = _term_choices()
    extra_items, extra_rows, extra_errors = [], [], []
    if request.method == "POST":
        extra_items, extra_rows, extra_errors = _parse_extra_charges()
    if form.validate_on_submit() and not extra_errors:
        existing = FeeStructure.query.filter_by(
            class_id=form.class_id.data, term_id=form.term_id.data
        ).first()
        if existing:
            flash("A fee structure already exists for that class and term.", "danger")
        else:
            structure = FeeStructure(
                class_id=form.class_id.data,
                term_id=form.term_id.data,
                tuition=form.tuition.data or 0,
                feeding=form.feeding.data or 0,
                transport=form.transport.data or 0,
                other=form.other.data or 0,
            )
            structure.items = [FeeItem(**item) for item in extra_items]
            db.session.add(structure)
            db.session.commit()
            flash("Fee structure created.", "success")
            return redirect(url_for("fees.structures", term_id=structure.term_id))
    for error in extra_errors:
        flash(error, "danger")
    if not extra_rows:
        extra_rows = [{"name": "", "amount": ""}]
    return render_template(
        "admin/fees/structure_form.html",
        form=form,
        structure=None,
        extra_rows=extra_rows,
    )


@fees_bp.route("/structures/<int:structure_id>/edit", methods=["GET", "POST"])
@login_required
@manage_required
def structure_edit(structure_id):
    structure = db.get_or_404(FeeStructure, structure_id)
    form = FeeStructureForm(obj=structure)
    form.class_id.choices = _class_choices()
    form.term_id.choices = _term_choices()
    extra_items, extra_rows, extra_errors = [], [], []
    if request.method == "POST":
        extra_items, extra_rows, extra_errors = _parse_extra_charges()
    if form.validate_on_submit() and not extra_errors:
        duplicate = FeeStructure.query.filter(
            FeeStructure.class_id == form.class_id.data,
            FeeStructure.term_id == form.term_id.data,
            FeeStructure.id != structure.id,
        ).first()
        if duplicate:
            flash("A fee structure already exists for that class and term.", "danger")
        else:
            structure.class_id = form.class_id.data
            structure.term_id = form.term_id.data
            structure.tuition = form.tuition.data or 0
            structure.feeding = form.feeding.data or 0
            structure.transport = form.transport.data or 0
            structure.other = form.other.data or 0
            structure.items = [FeeItem(**item) for item in extra_items]
            db.session.commit()
            flash("Fee structure updated.", "success")
            return redirect(url_for("fees.structures", term_id=structure.term_id))
    for error in extra_errors:
        flash(error, "danger")
    if request.method == "GET":
        extra_rows = [
            {"name": item.name, "amount": f"{item.amount:g}"}
            for item in structure.items
        ]
    if not extra_rows:
        extra_rows = [{"name": "", "amount": ""}]
    return render_template(
        "admin/fees/structure_form.html",
        form=form,
        structure=structure,
        extra_rows=extra_rows,
    )


@fees_bp.route("/structures/<int:structure_id>/delete", methods=["POST"])
@login_required
@manage_required
def structure_delete(structure_id):
    structure = db.get_or_404(FeeStructure, structure_id)
    term_id = structure.term_id
    db.session.delete(structure)
    db.session.commit()
    flash("Fee structure deleted.", "info")
    return redirect(url_for("fees.structures", term_id=term_id))


@fees_bp.route("/collections")
@login_required
@view_all_required
def collections():
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    year_start = today.replace(month=1, day=1)
    payments = Payment.query.order_by(Payment.paid_on.desc(), Payment.id.desc()).all()

    def sum_since(start):
        return round(
            sum(
                payment.amount
                for payment in payments
                if payment.paid_on and payment.paid_on >= start
            ),
            2,
        )

    today_total = round(
        sum(
            payment.amount
            for payment in payments
            if payment.paid_on == today
        ),
        2,
    )
    week_total = sum_since(week_start)
    month_total = sum_since(month_start)
    year_total = sum_since(year_start)

    month_days = defaultdict(lambda: {"total": 0, "count": 0})
    month_methods = defaultdict(float)
    for payment in payments:
        if not payment.paid_on or payment.paid_on < month_start:
            continue
        day = month_days[payment.paid_on]
        day["total"] += payment.amount
        day["count"] += 1
        month_methods[payment.method or "Cash"] += payment.amount

    daily_totals = [
        {
            "date": day,
            "total": round(values["total"], 2),
            "count": values["count"],
        }
        for day, values in sorted(month_days.items(), reverse=True)
    ]
    method_totals = [
        {"method": method, "total": round(total, 2)}
        for method, total in sorted(month_methods.items(), key=lambda item: -item[1])
    ]

    return render_template(
        "admin/fees/collections.html",
        today_total=today_total,
        week_total=week_total,
        month_total=month_total,
        year_total=year_total,
        week_start=week_start,
        month_start=month_start,
        daily_totals=daily_totals,
        method_totals=method_totals,
        recent_payments=payments[:20],
        payment_count_today=sum(
            1 for payment in payments if payment.paid_on == today
        ),
    )


@fees_bp.route("/invoices")
@login_required
@view_all_required
def invoices():
    terms = Term.query.order_by(Term.academic_year.desc(), Term.name).all()
    current = Term.query.filter_by(current=True).first()
    term_id = request.args.get("term_id", type=int)
    if not term_id and current:
        term_id = current.id
    term = db.session.get(Term, term_id) if term_id else None
    class_id = request.args.get("class_id", type=int)
    status = request.args.get("status", "").strip()

    query = Invoice.query.join(Student)
    if term:
        query = query.filter(Invoice.term_id == term.id)
    if class_id:
        query = query.filter(Student.class_id == class_id)
    all_invoices = query.all()

    billed = round(sum(item.amount for item in all_invoices), 2)
    collected = round(sum(item.amount_paid for item in all_invoices), 2)
    summary = {
        "billed": billed,
        "collected": collected,
        "outstanding": round(billed - collected, 2),
        "count": len(all_invoices),
    }

    items = all_invoices
    if status:
        items = [item for item in items if item.status == status]
    items.sort(key=lambda item: (item.student.last_name, item.student.first_name))

    return render_template(
        "admin/fees/invoices.html",
        invoices=items,
        terms=terms,
        term=term,
        term_id=term_id,
        classes=_class_choices(),
        class_id=class_id,
        status=status,
        summary=summary,
    )


@fees_bp.route("/invoices/generate", methods=["GET", "POST"])
@login_required
@manage_required
def generate():
    form = InvoiceGenerateForm()
    form.class_id.choices = _class_choices()
    form.term_id.choices = _term_choices()
    if request.method == "GET":
        form.due_date.data = date.today()
    if form.validate_on_submit():
        structure = FeeStructure.query.filter_by(
            class_id=form.class_id.data, term_id=form.term_id.data
        ).first()
        if not structure:
            flash(
                "Create a fee structure for that class and term before generating invoices.",
                "danger",
            )
            return render_template("admin/fees/generate.html", form=form)

        school_class = db.session.get(SchoolClass, form.class_id.data)
        students = [s for s in school_class.active_students]
        existing = {
            invoice.student_id
            for invoice in Invoice.query.filter_by(term_id=form.term_id.data).all()
        }
        created = 0
        for student in students:
            if student.id in existing:
                continue
            db.session.add(
                Invoice(
                    student_id=student.id,
                    term_id=form.term_id.data,
                    amount=structure.total,
                    due_date=form.due_date.data,
                )
            )
            created += 1
        db.session.commit()
        flash(f"{created} invoice(s) generated for {school_class.name}.", "success")
        return redirect(
            url_for(
                "fees.invoices",
                term_id=form.term_id.data,
                class_id=form.class_id.data,
            )
        )
    return render_template("admin/fees/generate.html", form=form)


@fees_bp.route("/invoices/<int:invoice_id>", methods=["GET", "POST"])
@login_required
@view_all_required
def invoice_detail(invoice_id):
    invoice = db.get_or_404(Invoice, invoice_id)
    form = PaymentForm()
    if form.validate_on_submit():
        if not current_user.can_manage:
            flash("Only the headmaster or an administrator can record payments.", "danger")
        elif form.amount.data > invoice.balance:
            flash(
                f"Payment exceeds the outstanding balance of {invoice.balance:,.2f}.",
                "danger",
            )
        else:
            payment = Payment(
                invoice_id=invoice.id,
                amount=form.amount.data,
                method=form.method.data,
                reference=(form.reference.data or "").strip() or None,
                paid_on=form.paid_on.data,
                recorded_by_id=current_user.id,
            )
            db.session.add(payment)
            db.session.commit()
            flash("Payment recorded successfully.", "success")
            return redirect(url_for("fees.invoice_detail", invoice_id=invoice.id))
    elif request.method == "GET":
        form.amount.data = invoice.balance if invoice.balance > 0 else None
    return render_template(
        "admin/fees/invoice_detail.html",
        invoice=invoice,
        form=form,
        payments=sorted(invoice.payments, key=lambda p: p.paid_on or date.today(), reverse=True),
    )


@fees_bp.route("/payments/<int:payment_id>/edit", methods=["GET", "POST"])
@login_required
@manage_required
def payment_edit(payment_id):
    payment = db.get_or_404(Payment, payment_id)
    invoice = payment.invoice
    form = PaymentForm(obj=payment)
    form.submit.label.text = "Save changes"

    other_paid = round(
        sum(item.amount for item in invoice.payments if item.id != payment.id), 2
    )
    max_allowed = round((invoice.amount or 0) - other_paid, 2)

    if form.validate_on_submit():
        if round(form.amount.data, 2) > max_allowed:
            flash(
                f"This payment cannot exceed the remaining invoice amount of {max_allowed:,.2f}.",
                "danger",
            )
        else:
            payment.amount = round(form.amount.data, 2)
            payment.method = form.method.data
            payment.reference = (form.reference.data or "").strip() or None
            payment.paid_on = form.paid_on.data
            db.session.commit()
            flash("Payment updated successfully.", "success")
            return redirect(url_for("fees.invoice_detail", invoice_id=invoice.id))

    return render_template(
        "admin/fees/payment_form.html",
        form=form,
        payment=payment,
        invoice=invoice,
        other_paid=other_paid,
        max_allowed=max_allowed,
    )


@fees_bp.route("/payments/<int:payment_id>/delete", methods=["POST"])
@login_required
@manage_required
def payment_delete(payment_id):
    payment = db.get_or_404(Payment, payment_id)
    invoice_id = payment.invoice_id
    amount = payment.amount
    db.session.delete(payment)
    db.session.commit()
    flash(
        f"Payment of {amount:,.2f} was removed. You can now record it against the correct learner's invoice.",
        "success",
    )
    return redirect(url_for("fees.invoice_detail", invoice_id=invoice_id))
