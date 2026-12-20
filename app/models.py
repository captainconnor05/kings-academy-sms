from datetime import date, datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.constants import ACADEMIC_EDIT_ROLES, MANAGE_ROLES, ROLE_LABELS, VIEW_ALL_ROLES
from app.extensions import db
from app.utils import age_from_dob, compute_grade, normalize_name, now


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="teacher")
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=now, nullable=False)

    staff = db.relationship("Staff", back_populates="user", uselist=False)

    @property
    def is_active(self):  # required by Flask-Login
        return bool(self.active)

    @property
    def role_key(self):
        return (self.role or "teacher").strip().lower()

    @property
    def role_label(self):
        return ROLE_LABELS.get(
            self.role_key, self.role_key.replace("_", " ").title()
        )

    @property
    def is_admin(self):
        return self.role_key == "admin"

    @property
    def can_view_all(self):
        return self.role_key in VIEW_ALL_ROLES

    @property
    def can_manage(self):
        return self.role_key in MANAGE_ROLES

    @property
    def can_edit_academics(self):
        return self.role_key in ACADEMIC_EDIT_ROLES

    @db.validates("role")
    def _normalize_role(self, key, role):
        return (role or "teacher").strip().lower()

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.email}>"


class Staff(db.Model):
    __tablename__ = "staff"

    id = db.Column(db.Integer, primary_key=True)
    staff_no = db.Column(db.String(30), unique=True, nullable=False, index=True)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    gender = db.Column(db.String(10))
    phone = db.Column(db.String(30))
    email = db.Column(db.String(120))
    position = db.Column(db.String(60), default="Class Teacher")
    qualification = db.Column(db.String(150))
    date_joined = db.Column(db.Date, default=date.today)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=now, nullable=False)

    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    user = db.relationship("User", back_populates="staff")

    classes = db.relationship(
        "SchoolClass",
        back_populates="class_teacher",
        foreign_keys="SchoolClass.class_teacher_id",
    )

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def __repr__(self):
        return f"<Staff {self.full_name}>"


class SchoolClass(db.Model):
    __tablename__ = "classes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False)
    level = db.Column(db.String(40), nullable=False)
    capacity = db.Column(db.Integer, default=30)
    order_index = db.Column(db.Integer, default=0)
    class_teacher_id = db.Column(db.Integer, db.ForeignKey("staff.id"), nullable=True)

    class_teacher = db.relationship(
        "Staff", back_populates="classes", foreign_keys=[class_teacher_id]
    )
    students = db.relationship("Student", back_populates="school_class")
    fee_structures = db.relationship(
        "FeeStructure", back_populates="school_class", cascade="all, delete-orphan"
    )

    @property
    def active_students(self):
        return [s for s in self.students if s.status == "Active"]

    @property
    def student_count(self):
        return len(self.active_students)

    @property
    def occupancy(self):
        if not self.capacity:
            return 0
        return min(100, round((self.student_count / self.capacity) * 100))

    def __repr__(self):
        return f"<SchoolClass {self.name}>"


class Student(db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    admission_no = db.Column(db.String(40), unique=True, nullable=False, index=True)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    other_names = db.Column(db.String(80))
    gender = db.Column(db.String(10))
    date_of_birth = db.Column(db.Date)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    guardian_name = db.Column(db.String(120))
    guardian_phone = db.Column(db.String(30))
    guardian_email = db.Column(db.String(120))
    address = db.Column(db.Text)
    status = db.Column(db.String(20), default="Active", nullable=False)
    date_admitted = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=now, nullable=False)

    school_class = db.relationship("SchoolClass", back_populates="students")
    attendance = db.relationship(
        "Attendance", back_populates="student", cascade="all, delete-orphan"
    )
    results = db.relationship(
        "Result", back_populates="student", cascade="all, delete-orphan"
    )
    invoices = db.relationship(
        "Invoice", back_populates="student", cascade="all, delete-orphan"
    )

    @db.validates("first_name", "last_name", "other_names", "guardian_name")
    def _normalize_names(self, key, value):
        return normalize_name(value)

    @property
    def full_name(self):
        name = f"{self.first_name} {self.last_name}"
        if self.other_names:
            name += f" {self.other_names}"
        return name.strip()

    @property
    def age(self):
        return age_from_dob(self.date_of_birth)

    @classmethod
    def next_admission_no(cls):
        year = date.today().year
        sequence = cls.query.count() + 1
        while cls.query.filter_by(admission_no=f"KA/{year}/{sequence:04d}").first():
            sequence += 1
        return f"KA/{year}/{sequence:04d}"

    def __repr__(self):
        return f"<Student {self.full_name}>"


class Subject(db.Model):
    __tablename__ = "subjects"
    __table_args__ = (db.UniqueConstraint("name", "level", name="uq_subject_name_level"),)

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    level = db.Column(db.String(40), nullable=False)
    active = db.Column(db.Boolean, nullable=False, default=True)

    results = db.relationship("Result", back_populates="subject")

    def __repr__(self):
        return f"<Subject {self.name}>"


class Term(db.Model):
    __tablename__ = "terms"
    __table_args__ = (
        db.UniqueConstraint("name", "academic_year", name="uq_term_year_name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), nullable=False)
    academic_year = db.Column(db.String(20), nullable=False)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    current = db.Column(db.Boolean, nullable=False, default=False)

    fee_structures = db.relationship("FeeStructure", back_populates="term")
    invoices = db.relationship("Invoice", back_populates="term")
    results = db.relationship("Result", back_populates="term")

    @property
    def label(self):
        return f"{self.academic_year} · {self.name}"

    def __repr__(self):
        return f"<Term {self.label}>"


class Attendance(db.Model):
    __tablename__ = "attendance"
    __table_args__ = (
        db.UniqueConstraint("student_id", "date", name="uq_attendance_student_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    date = db.Column(db.Date, nullable=False, default=date.today)
    status = db.Column(db.String(20), nullable=False, default="Present")
    note = db.Column(db.String(200))
    recorded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=now, nullable=False)

    student = db.relationship("Student", back_populates="attendance")
    school_class = db.relationship("SchoolClass")
    recorded_by = db.relationship("User")


class Result(db.Model):
    __tablename__ = "results"
    __table_args__ = (
        db.UniqueConstraint(
            "student_id", "subject_id", "term_id", name="uq_result_student_subject_term"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id"), nullable=False)
    term_id = db.Column(db.Integer, db.ForeignKey("terms.id"), nullable=False)
    class_score = db.Column(db.Float, nullable=False, default=0)
    exam_score = db.Column(db.Float, nullable=False, default=0)
    total = db.Column(db.Float, nullable=False, default=0)
    grade = db.Column(db.String(2))
    remark = db.Column(db.String(40))
    teacher_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=now, nullable=False)
    updated_at = db.Column(db.DateTime, default=now, onupdate=now, nullable=False)

    student = db.relationship("Student", back_populates="results")
    subject = db.relationship("Subject", back_populates="results")
    term = db.relationship("Term", back_populates="results")
    school_class = db.relationship("SchoolClass")
    teacher = db.relationship("User")

    def apply_scores(self, class_score: float, exam_score: float):
        self.class_score = round(float(class_score), 2)
        self.exam_score = round(float(exam_score), 2)
        self.total = round(self.class_score + self.exam_score, 2)
        self.grade, self.remark = compute_grade(self.total)


class FeeStructure(db.Model):
    __tablename__ = "fee_structures"
    __table_args__ = (
        db.UniqueConstraint("class_id", "term_id", name="uq_fee_class_term"),
    )

    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"), nullable=False)
    term_id = db.Column(db.Integer, db.ForeignKey("terms.id"), nullable=False)
    tuition = db.Column(db.Float, nullable=False, default=0)
    feeding = db.Column(db.Float, nullable=False, default=0)
    transport = db.Column(db.Float, nullable=False, default=0)
    other = db.Column(db.Float, nullable=False, default=0)

    school_class = db.relationship("SchoolClass", back_populates="fee_structures")
    term = db.relationship("Term", back_populates="fee_structures")
    items = db.relationship(
        "FeeItem",
        back_populates="structure",
        cascade="all, delete-orphan",
        order_by="FeeItem.order_index",
    )

    @property
    def total(self):
        extras = sum((item.amount or 0) for item in self.items)
        return round(
            (self.tuition or 0)
            + (self.feeding or 0)
            + (self.transport or 0)
            + (self.other or 0)
            + extras,
            2,
        )


class FeeItem(db.Model):
    __tablename__ = "fee_items"

    id = db.Column(db.Integer, primary_key=True)
    fee_structure_id = db.Column(
        db.Integer, db.ForeignKey("fee_structures.id"), nullable=False, index=True
    )
    name = db.Column(db.String(80), nullable=False)
    amount = db.Column(db.Float, nullable=False, default=0)
    order_index = db.Column(db.Integer, nullable=False, default=0)

    structure = db.relationship("FeeStructure", back_populates="items")


class Invoice(db.Model):
    __tablename__ = "invoices"
    __table_args__ = (
        db.UniqueConstraint("student_id", "term_id", name="uq_invoice_student_term"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    term_id = db.Column(db.Integer, db.ForeignKey("terms.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False, default=0)
    due_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=now, nullable=False)

    student = db.relationship("Student", back_populates="invoices")
    term = db.relationship("Term", back_populates="invoices")
    payments = db.relationship(
        "Payment", back_populates="invoice", cascade="all, delete-orphan"
    )

    @property
    def amount_paid(self):
        return round(sum(p.amount for p in self.payments), 2)

    @property
    def balance(self):
        return round((self.amount or 0) - self.amount_paid, 2)

    @property
    def status(self):
        if self.amount_paid <= 0:
            return "Unpaid"
        if self.balance <= 0:
            return "Paid"
        return "Part payment"

    @property
    def status_css(self):
        return {"Paid": "success", "Part payment": "warning", "Unpaid": "danger"}.get(
            self.status, "secondary"
        )


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoices.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    method = db.Column(db.String(30), default="Cash")
    reference = db.Column(db.String(80))
    paid_on = db.Column(db.Date, default=date.today)
    recorded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=now, nullable=False)

    invoice = db.relationship("Invoice", back_populates="payments")
    recorded_by = db.relationship("User")


class Announcement(db.Model):
    __tablename__ = "announcements"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    slug = db.Column(db.String(180), unique=True, nullable=False, index=True)
    category = db.Column(db.String(20), default="News", nullable=False)
    summary = db.Column(db.String(300))
    body = db.Column(db.Text, nullable=False)
    image = db.Column(db.String(255))
    event_date = db.Column(db.Date)
    published = db.Column(db.Boolean, nullable=False, default=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, default=now, nullable=False)

    author = db.relationship("User")

    @property
    def is_event(self):
        return self.category == "Event"


class AdmissionApplication(db.Model):
    __tablename__ = "admission_applications"

    id = db.Column(db.Integer, primary_key=True)
    child_name = db.Column(db.String(120), nullable=False)
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.String(10))
    level_applied = db.Column(db.String(40), nullable=False)
    guardian_name = db.Column(db.String(120), nullable=False)
    guardian_phone = db.Column(db.String(30), nullable=False)
    guardian_email = db.Column(db.String(120))
    message = db.Column(db.Text)
    status = db.Column(db.String(20), default="Pending", nullable=False)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=now, nullable=False)
    reviewed_at = db.Column(db.DateTime)

    @db.validates("child_name", "guardian_name")
    def _normalize_names(self, key, value):
        return normalize_name(value)

    @property
    def status_css(self):
        return {
            "Pending": "warning",
            "Approved": "info",
            "Rejected": "danger",
            "Enrolled": "success",
        }.get(self.status, "secondary")


class ContactMessage(db.Model):
    __tablename__ = "contact_messages"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30))
    subject = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=now, nullable=False)


class GalleryImage(db.Model):
    __tablename__ = "gallery_images"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    caption = db.Column(db.String(255))
    category = db.Column(db.String(30), default="Campus")
    image = db.Column(db.String(255), nullable=False)
    order_index = db.Column(db.Integer, default=0)
