from datetime import date

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DateField,
    FloatField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    NumberRange,
    Optional,
    ValidationError,
)

from app.constants import (
    ADMISSION_LEVELS,
    ANNOUNCEMENT_CATEGORIES,
    GALLERY_CATEGORIES,
    GENDERS,
    LEVELS,
    PAYMENT_METHODS,
    PORTAL_ROLE_CHOICES,
    STAFF_POSITIONS,
    STUDENT_STATUSES,
)


class LoginForm(FlaskForm):
    email = StringField("Email address", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Keep me signed in")
    submit = SubmitField("Sign in")


class StudentForm(FlaskForm):
    first_name = StringField("First name", validators=[DataRequired(), Length(max=80)])
    last_name = StringField("Surname", validators=[DataRequired(), Length(max=80)])
    other_names = StringField("Other names", validators=[Optional(), Length(max=80)])
    gender = SelectField("Gender", choices=[(g, g) for g in GENDERS], validators=[DataRequired()])
    date_of_birth = DateField("Date of birth", validators=[Optional()])
    class_id = SelectField("Class", coerce=int, validators=[DataRequired()])
    guardian_name = StringField("Parent / guardian name", validators=[Optional(), Length(max=120)])
    guardian_phone = StringField("Parent / guardian phone", validators=[Optional(), Length(max=30)])
    guardian_email = StringField("Parent / guardian email", validators=[Optional(), Email(), Length(max=120)])
    address = TextAreaField("Residential address", validators=[Optional()])
    status = SelectField("Status", choices=[(s, s) for s in STUDENT_STATUSES], default="Active")
    date_admitted = DateField("Date admitted", validators=[Optional()])
    submit = SubmitField("Save student")

    def validate_date_of_birth(self, field):
        if field.data and field.data > date.today():
            raise ValidationError("Date of birth cannot be in the future.")


class StaffForm(FlaskForm):
    first_name = StringField("First name", validators=[DataRequired(), Length(max=80)])
    last_name = StringField("Surname", validators=[DataRequired(), Length(max=80)])
    gender = SelectField("Gender", choices=[("", "Select"), *[(g, g) for g in GENDERS]])
    phone = StringField("Phone", validators=[Optional(), Length(max=30)])
    email = StringField("Email", validators=[Optional(), Email(), Length(max=120)])
    position = SelectField("Position", choices=[(p, p) for p in STAFF_POSITIONS])
    qualification = StringField("Qualification", validators=[Optional(), Length(max=150)])
    date_joined = DateField("Date joined", validators=[Optional()])
    active = BooleanField("Currently employed", default=True)
    enable_portal = BooleanField("Create a portal login for this staff member")
    portal_role = SelectField("Portal role", choices=PORTAL_ROLE_CHOICES, default="teacher")
    portal_password = PasswordField(
        "Temporary password", validators=[Optional(), Length(min=8, max=128)]
    )
    submit = SubmitField("Save staff member")


class ClassForm(FlaskForm):
    name = StringField("Class name", validators=[DataRequired(), Length(max=40)])
    level = SelectField("Level", choices=[(l, l) for l in LEVELS], validators=[DataRequired()])
    capacity = IntegerField("Capacity", validators=[Optional(), NumberRange(min=1, max=200)], default=30)
    class_teacher_id = SelectField("Class teacher", coerce=int, validators=[Optional()])
    order_index = IntegerField("Display order", validators=[Optional(), NumberRange(min=0)], default=0)
    submit = SubmitField("Save class")


class SubjectForm(FlaskForm):
    name = StringField("Subject name", validators=[DataRequired(), Length(max=80)])
    code = StringField("Subject code", validators=[DataRequired(), Length(max=20)])
    level = SelectField("Level", choices=[(l, l) for l in LEVELS], validators=[DataRequired()])
    active = BooleanField("Active", default=True)
    submit = SubmitField("Save subject")


class TermForm(FlaskForm):
    name = StringField("Term name", validators=[DataRequired(), Length(max=30)])
    academic_year = StringField("Academic year", validators=[DataRequired(), Length(max=20)])
    start_date = DateField("Start date", validators=[Optional()])
    end_date = DateField("End date", validators=[Optional()])
    current = BooleanField("Set as current term")
    submit = SubmitField("Save term")

    def validate_end_date(self, field):
        if self.start_date.data and field.data and field.data < self.start_date.data:
            raise ValidationError("End date must be after the start date.")


class AnnouncementForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=160)])
    category = SelectField("Category", choices=[(c, c) for c in ANNOUNCEMENT_CATEGORIES])
    summary = StringField("Short summary", validators=[Optional(), Length(max=300)])
    body = TextAreaField("Content", validators=[DataRequired()])
    image = StringField("Image URL or path", validators=[Optional(), Length(max=255)])
    event_date = DateField("Event date", validators=[Optional()])
    published = BooleanField("Published", default=True)
    submit = SubmitField("Save post")


class GalleryForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=120)])
    caption = StringField("Caption", validators=[Optional(), Length(max=255)])
    category = SelectField("Category", choices=[(c, c) for c in GALLERY_CATEGORIES])
    image = StringField("Image URL or path", validators=[DataRequired(), Length(max=255)])
    order_index = IntegerField("Display order", validators=[Optional(), NumberRange(min=0)], default=0)
    submit = SubmitField("Save image")


class FeeStructureForm(FlaskForm):
    class_id = SelectField("Class", coerce=int, validators=[DataRequired()])
    term_id = SelectField("Term", coerce=int, validators=[DataRequired()])
    tuition = FloatField("Tuition", validators=[NumberRange(min=0)], default=0)
    feeding = FloatField("Feeding", validators=[NumberRange(min=0)], default=0)
    transport = FloatField("Transport", validators=[NumberRange(min=0)], default=0)
    other = FloatField("Other charges", validators=[NumberRange(min=0)], default=0)
    submit = SubmitField("Save fee structure")


class InvoiceGenerateForm(FlaskForm):
    class_id = SelectField("Class", coerce=int, validators=[DataRequired()])
    term_id = SelectField("Term", coerce=int, validators=[DataRequired()])
    due_date = DateField("Due date", validators=[Optional()])
    submit = SubmitField("Generate invoices")


class PaymentForm(FlaskForm):
    amount = FloatField("Amount", validators=[DataRequired(), NumberRange(min=0.01)])
    method = SelectField("Payment method", choices=[(m, m) for m in PAYMENT_METHODS])
    reference = StringField("Reference / receipt number", validators=[Optional(), Length(max=80)])
    paid_on = DateField("Payment date", validators=[DataRequired()], default=date.today)
    submit = SubmitField("Record payment")


class ApplicationForm(FlaskForm):
    child_name = StringField("Child's full name", validators=[DataRequired(), Length(max=120)])
    date_of_birth = DateField("Child's date of birth", validators=[Optional()])
    gender = SelectField("Gender", choices=[("", "Select"), *[(g, g) for g in GENDERS]])
    level_applied = SelectField(
        "Class applying for", choices=[(c, c) for c in ADMISSION_LEVELS], validators=[DataRequired()]
    )
    guardian_name = StringField("Parent / guardian name", validators=[DataRequired(), Length(max=120)])
    guardian_phone = StringField("Phone number", validators=[DataRequired(), Length(max=30)])
    guardian_email = StringField("Email address", validators=[Optional(), Email(), Length(max=120)])
    message = TextAreaField("Additional information", validators=[Optional()])
    submit = SubmitField("Submit application")

    def validate_date_of_birth(self, field):
        if field.data and field.data > date.today():
            raise ValidationError("Date of birth cannot be in the future.")


class ContactForm(FlaskForm):
    name = StringField("Your name", validators=[DataRequired(), Length(max=120)])
    email = StringField("Email address", validators=[DataRequired(), Email(), Length(max=120)])
    phone = StringField("Phone number", validators=[Optional(), Length(max=30)])
    subject = StringField("Subject", validators=[DataRequired(), Length(max=160)])
    message = TextAreaField("Message", validators=[DataRequired()])
    submit = SubmitField("Send message")


class SchoolSettingsForm(FlaskForm):
    name = StringField("School name", validators=[DataRequired(), Length(max=120)])
    short_name = StringField("Short name", validators=[DataRequired(), Length(max=20)])
    tagline = StringField("Tagline", validators=[Optional(), Length(max=120)])
    motto = StringField("Motto", validators=[Optional(), Length(max=160)])
    email = StringField("Email address", validators=[Optional(), Email(), Length(max=120)])
    phone = StringField("Phone number", validators=[Optional(), Length(max=30)])
    phone_alt = StringField("Alternate phone", validators=[Optional(), Length(max=30)])
    address = StringField("Address", validators=[Optional(), Length(max=200)])
    working_hours = StringField(
        "Working hours", validators=[Optional(), Length(max=120)]
    )
    currency = StringField("Currency symbol", validators=[Optional(), Length(max=10)])
    submit = SubmitField("Save settings")


class AccountForm(FlaskForm):
    current_password = PasswordField("Current password", validators=[DataRequired()])
    new_password = PasswordField(
        "New password", validators=[DataRequired(), Length(min=8, max=128)]
    )
    confirm_password = PasswordField(
        "Confirm new password", validators=[DataRequired(), EqualTo("new_password", message="Passwords must match.")]
    )
    submit = SubmitField("Update password")


class PasswordResetForm(FlaskForm):
    email = StringField(
        "Email address", validators=[DataRequired(), Email(), Length(max=120)]
    )
    new_password = PasswordField(
        "New password", validators=[DataRequired(), Length(min=8, max=128)]
    )
    confirm_password = PasswordField(
        "Confirm new password",
        validators=[DataRequired(), EqualTo("new_password", message="Passwords must match.")],
    )
    submit = SubmitField("Reset password")
