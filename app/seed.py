"""Demonstration data for the school portal.

Run with:  flask --app run.py seed --reset
"""

import random
from datetime import date, timedelta

from app.constants import CLASS_DEFINITIONS, SUBJECT_PRESETS
from app.extensions import db
from app.models import (
    AdmissionApplication,
    Announcement,
    Attendance,
    ContactMessage,
    FeeStructure,
    GalleryImage,
    Invoice,
    Payment,
    Result,
    SchoolClass,
    Staff,
    Student,
    Subject,
    Term,
    User,
)
from app.utils import slugify

MALE_NAMES = [
    "Kwame", "Kofi", "Yaw", "Kojo", "Kwabena", "Kwaku", "Nana", "Daniel",
    "Samuel", "Emmanuel", "Isaac", "Joshua", "Michael", "Elijah", "Prince",
    "Kelvin", "Godfred", "Richmond", "Stephen", "Bright", "Caleb", "Nathan",
]

FEMALE_NAMES = [
    "Ama", "Akosua", "Adwoa", "Abena", "Efua", "Esi", "Afia", "Yaa",
    "Grace", "Mary", "Priscilla", "Esther", "Comfort", "Gifty", "Sandra",
    "Naomi", "Ruth", "Elizabeth", "Victoria", "Mabel", "Joyce", "Linda",
]

SURNAMES = [
    "Mensah", "Boateng", "Asante", "Owusu", "Adjei", "Danso", "Nyarko",
    "Antwi", "Frimpong", "Appiah", "Osei", "Agyemang", "Bediako", "Quaye",
    "Tetteh", "Amoah", "Sarpong", "Adu", "Ackah", "Bonsu", "Darko", "Larbi",
]

CLASS_AGES = {
    "Creche": 2,
    "Nursery 1": 3,
    "Nursery 2": 4,
    "KG 1": 4,
    "KG 2": 5,
    "Primary 1": 6,
    "Primary 2": 7,
    "Primary 3": 8,
    "Primary 4": 9,
    "Primary 5": 10,
    "Primary 6": 11,
    "JHS 1": 12,
    "JHS 2": 13,
    "JHS 3": 14,
}


def _seed_staff():
    people = [
        ("Nana", "Mensah", "Male", "Headmaster", "M.Ed Educational Leadership"),
        ("Akosua", "Boateng", "Female", "Assistant Head", "B.Ed Basic Education"),
        ("Kofi", "Asante", "Male", "Class Teacher", "B.Ed Mathematics"),
        ("Ama", "Serwaa", "Female", "Class Teacher", "B.Ed Early Childhood Education"),
        ("Yaw", "Owusu", "Male", "Subject Teacher", "B.Sc Physics"),
        ("Efua", "Danso", "Female", "Class Teacher", "Diploma in Basic Education"),
        ("Kwabena", "Adjei", "Male", "Subject Teacher", "B.A Social Studies"),
        ("Abena", "Nyarko", "Female", "Caregiver", "Certificate in Early Childhood"),
        ("Kojo", "Antwi", "Male", "Accountant", "B.Com Accounting"),
        ("Adwoa", "Frimpong", "Female", "Administrator", "B.A Business Administration"),
    ]
    staff_members = []
    for index, (first, last, gender, position, qualification) in enumerate(people, start=1):
        staff = Staff(
            staff_no=f"KA/STF/{index:04d}",
            first_name=first,
            last_name=last,
            gender=gender,
            phone=f"+233 24 {1000000 + index * 13579:07d}",
            email=f"{first.lower()}.{last.lower()}@kingsacademy.edu.gh",
            position=position,
            qualification=qualification,
            date_joined=date(2018 + (index % 6), ((index % 12) + 1), min(index, 28)),
        )
        db.session.add(staff)
        staff_members.append(staff)
    db.session.flush()
    return staff_members


def _seed_classes(staff_members):
    classes = []
    teachers = [s for s in staff_members if "Teacher" in s.position or "Head" in s.position]
    for index, (name, level) in enumerate(CLASS_DEFINITIONS):
        school_class = SchoolClass(
            name=name,
            level=level,
            capacity=30,
            order_index=index,
            class_teacher_id=teachers[index % len(teachers)].id if teachers else None,
        )
        db.session.add(school_class)
        classes.append(school_class)
    db.session.flush()
    return classes


def _seed_subjects():
    for level, presets in SUBJECT_PRESETS.items():
        for name, code in presets:
            db.session.add(Subject(name=name, code=code, level=level))
    db.session.flush()


def _seed_terms():
    today = date.today()
    start_year = today.year if today.month >= 9 else today.year - 1
    academic_year = f"{start_year}/{start_year + 1}"
    terms = [
        Term(
            name="Term 1",
            academic_year=academic_year,
            start_date=date(start_year, 9, 8),
            end_date=date(start_year, 12, 18),
            current=True,
        ),
        Term(
            name="Term 2",
            academic_year=academic_year,
            start_date=date(start_year + 1, 1, 12),
            end_date=date(start_year + 1, 4, 2),
        ),
        Term(
            name="Term 3",
            academic_year=academic_year,
            start_date=date(start_year + 1, 4, 20),
            end_date=date(start_year + 1, 7, 23),
        ),
    ]
    db.session.add_all(terms)
    db.session.flush()
    return terms, start_year


def _seed_students(classes, rng):
    students = []
    counter = 1
    for school_class in classes:
        base_age = CLASS_AGES.get(school_class.name, 6)
        for _ in range(3):
            gender = rng.choice(["Male", "Female"])
            first = rng.choice(MALE_NAMES if gender == "Male" else FEMALE_NAMES)
            last = rng.choice(SURNAMES)
            dob_year = date.today().year - base_age - rng.choice([0, 0, 0, 1])
            student = Student(
                admission_no=f"KA/{date.today().year - rng.randint(0, 3)}/{counter:04d}",
                first_name=first,
                last_name=last,
                other_names=rng.choice(["", "", "", "Nana", "Maame", "Junior"]),
                gender=gender,
                date_of_birth=date(dob_year, rng.randint(1, 12), rng.randint(1, 28)),
                class_id=school_class.id,
                guardian_name=f"{rng.choice(['Mr.', 'Mrs.', 'Ms.'])} {rng.choice(SURNAMES)}",
                guardian_phone=f"+233 20 {rng.randint(1000000, 9999999):07d}",
                guardian_email=f"parent{counter}@example.com",
                address=f"{rng.randint(1, 40)} {rng.choice(['Cedar', 'Palm', 'Baobab', 'Acacia', 'Mahogany'])} "
                f"{rng.choice(['Street', 'Close', 'Avenue'])}, Winneba, Central Region",
                status="Active",
                date_admitted=date(date.today().year - rng.randint(0, 3), 9, 8),
            )
            db.session.add(student)
            students.append(student)
            counter += 1
    db.session.flush()
    return students


def _seed_fees(classes, terms, students, rng, admin_id):
    current_term = terms[0]
    tuition_by_level = {
        "Creche": 900,
        "Nursery": 1000,
        "Kindergarten": 1100,
        "Lower Primary": 1200,
        "Upper Primary": 1300,
        "JHS": 1500,
    }
    structures = {}
    for school_class in classes:
        structure = FeeStructure(
            class_id=school_class.id,
            term_id=current_term.id,
            tuition=tuition_by_level.get(school_class.level, 1200),
            feeding=450,
            transport=250,
            other=150,
        )
        db.session.add(structure)
        structures[school_class.id] = structure
    db.session.flush()

    today = date.today()
    for student in students:
        structure = structures[student.class_id]
        invoice = Invoice(
            student_id=student.id,
            term_id=current_term.id,
            amount=structure.total,
            due_date=current_term.start_date + timedelta(days=30),
        )
        db.session.add(invoice)
        db.session.flush()

        roll = rng.random()
        if roll < 0.58:
            paid = invoice.amount
        elif roll < 0.82:
            paid = round(invoice.amount * rng.uniform(0.35, 0.8), 2)
        else:
            paid = 0
        if paid > 0:
            max_days = max(0, (today - current_term.start_date).days)
            db.session.add(
                Payment(
                    invoice_id=invoice.id,
                    amount=paid,
                    method=rng.choice(["Cash", "Mobile Money", "Bank Transfer", "Cheque"]),
                    reference=f"RCT-{rng.randint(10000, 99999)}",
                    paid_on=current_term.start_date + timedelta(days=rng.randint(0, max_days)),
                    recorded_by_id=admin_id,
                )
            )
    db.session.flush()


def _seed_attendance(students, rng, admin_id):
    weekdays = []
    cursor = date.today()
    while len(weekdays) < 12:
        if cursor.weekday() < 5:
            weekdays.append(cursor)
        cursor -= timedelta(days=1)

    for day in weekdays:
        for student in students:
            status = rng.choices(
                ["Present", "Absent", "Late", "Excused"], weights=[88, 5, 4, 3], k=1
            )[0]
            db.session.add(
                Attendance(
                    student_id=student.id,
                    class_id=student.class_id,
                    date=day,
                    status=status,
                    recorded_by_id=admin_id,
                )
            )
    db.session.flush()


def _seed_results(classes, students, terms, rng, admin_id):
    current_term = terms[0]
    target_names = {"Primary 6", "JHS 1", "JHS 2", "JHS 3"}
    for school_class in classes:
        if school_class.name not in target_names:
            continue
        subjects = Subject.query.filter_by(level=school_class.level, active=True).all()
        class_students = [s for s in students if s.class_id == school_class.id]
        for student in class_students:
            for subject in subjects:
                result = Result(
                    student_id=student.id,
                    class_id=school_class.id,
                    subject_id=subject.id,
                    term_id=current_term.id,
                    teacher_id=admin_id,
                )
                result.apply_scores(
                    class_score=round(rng.uniform(14, 30), 1),
                    exam_score=round(rng.uniform(30, 68), 1),
                )
                db.session.add(result)
    db.session.flush()


def _seed_content(admin_id):
    announcements = [
        {
            "title": "2026/2027 Admissions Now Open",
            "category": "News",
            "summary": "Applications are open for Creche through JHS 3 for the new academic year.",
            "body": (
                "We are delighted to announce that admissions for the 2026/2027 academic year "
                "are now open for all classes, from Creche to JHS 3.\n\n"
                "Our admissions team is available to guide families through the process. "
                "Submit an application online or visit the school office to collect a form.\n\n"
                "Early applications are encouraged as places are limited in each class."
            ),
            "image": "/static/img/gallery-campus.svg",
        },
        {
            "title": "Annual Speech and Prize-Giving Day",
            "category": "Event",
            "summary": "Join us as we celebrate academic excellence and the achievements of our learners.",
            "body": (
                "Our Annual Speech and Prize-Giving Day will bring together learners, parents, "
                "staff and invited guests for a morning of celebration.\n\n"
                "The event will feature student performances, an address by the Headmaster and "
                "the presentation of awards for academic excellence and character.\n\n"
                "Parents are kindly requested to arrive by 8:30 a.m."
            ),
            "image": "/static/img/gallery-graduation.svg",
            "event_date": date(date.today().year, 11, 27),
        },
        {
            "title": "End of Term Examination Timetable",
            "category": "Announcement",
            "summary": "The timetable for end-of-term examinations is now available.",
            "body": (
                "The end-of-term examinations will begin in the second week of December. "
                "Learners should report to school by 7:30 a.m. each day.\n\n"
                "Please ensure that all learners come to school with the necessary stationery. "
                "The detailed timetable has been shared with class teachers."
            ),
            "image": "/static/img/gallery-classroom.svg",
        },
        {
            "title": "Inter-House Sports Festival",
            "category": "Event",
            "summary": "Four houses will compete for the championship in our annual sports festival.",
            "body": (
                "Our annual Inter-House Sports Festival returns with a full day of athletics, "
                "team sports and house spirit.\n\n"
                "Learners should wear their house colours and bring plenty of water. "
                "Parents and guardians are warmly invited to cheer on the teams."
            ),
            "image": "/static/img/gallery-sports.svg",
            "event_date": date(date.today().year, 11, 20),
        },
        {
            "title": "New STEM and Robotics Club Launched",
            "category": "News",
            "summary": "Learners now have the opportunity to explore coding, robotics and design thinking.",
            "body": (
                "We have launched a new STEM and Robotics Club for learners in Upper Primary and JHS.\n\n"
                "The club meets every Wednesday afternoon and introduces learners to coding, "
                "robotics, and design thinking through practical projects.\n\n"
                "Registration is open at the school office."
            ),
            "image": "/static/img/gallery-ict.svg",
        },
        {
            "title": "Parents-Teacher Association Meeting",
            "category": "Event",
            "summary": "A general PTA meeting will be held to discuss learner progress and school projects.",
            "body": (
                "The Parent-Teacher Association invites all parents and guardians to its general meeting.\n\n"
                "The meeting will cover learner progress, the end-of-term examinations and upcoming "
                "school projects. Your presence and contribution are highly valued."
            ),
            "image": "/static/img/gallery-assembly.svg",
            "event_date": date(date.today().year, 11, 13),
        },
    ]

    for item in announcements:
        db.session.add(
            Announcement(
                title=item["title"],
                slug=slugify(item["title"]),
                category=item["category"],
                summary=item["summary"],
                body=item["body"],
                image=item["image"],
                event_date=item.get("event_date"),
                published=True,
                author_id=admin_id,
            )
        )

    gallery = [
        ("Our Campus", "A safe and welcoming learning environment.", "Campus", "/static/img/gallery-campus.svg"),
        ("Bright Classrooms", "Engaging lessons in well-resourced classrooms.", "Classroom", "/static/img/gallery-classroom.svg"),
        ("Science Laboratory", "Hands-on experiments from Primary 4 upwards.", "Classroom", "/static/img/gallery-lab.svg"),
        ("School Library", "A love for reading starts here.", "Campus", "/static/img/gallery-library.svg"),
        ("Sports Day", "Building teamwork, discipline and healthy habits.", "Sports", "/static/img/gallery-sports.svg"),
        ("Creative Arts", "Music, drama and visual arts for every learner.", "Arts", "/static/img/gallery-arts.svg"),
        ("Graduation Day", "Celebrating our JHS 3 learners.", "Events", "/static/img/gallery-graduation.svg"),
        ("ICT Lab", "Digital skills for the future.", "Classroom", "/static/img/gallery-ict.svg"),
        ("Morning Assembly", "A community that learns and grows together.", "Events", "/static/img/gallery-assembly.svg"),
    ]
    for index, (title, caption, category, image) in enumerate(gallery):
        db.session.add(
            GalleryImage(
                title=title,
                caption=caption,
                category=category,
                image=image,
                order_index=index,
            )
        )

    applications = [
        ("Nana Ama Ofori", "Female", "Nursery 1", "Mrs. Akua Ofori", "+233 24 445 1122", "Pending"),
        ("Michael Tetteh", "Male", "Primary 3", "Mr. Daniel Tetteh", "+233 20 887 3344", "Pending"),
        ("Sarah Appiah", "Female", "JHS 1", "Mrs. Comfort Appiah", "+233 27 552 8899", "Pending"),
        ("Prince Bediako", "Male", "KG 2", "Mr. Samuel Bediako", "+233 24 771 6655", "Enrolled"),
    ]
    for name, gender, level, guardian, phone, status in applications:
        db.session.add(
            AdmissionApplication(
                child_name=name,
                gender=gender,
                level_applied=level,
                guardian_name=guardian,
                guardian_phone=phone,
                guardian_email=f"{guardian.split()[-1].lower()}@example.com",
                message="Please consider our application for the new academic year.",
                status=status,
            )
        )

    messages = [
        ("Mrs. Linda Quaye", "linda.quaye@example.com", "School bus route", "Good morning, please could you share the updated school bus route for Winneba?"),
        ("Mr. Isaac Amoah", "isaac.amoah@example.com", "PTA meeting", "I would like to confirm the time for the next PTA meeting. Thank you."),
        ("Ms. Gifty Larbi", "gifty.larbi@example.com", "Admissions enquiry", "Is there a space available in Primary 2 for the coming term?"),
    ]
    for name, email, subject, body in messages:
        db.session.add(
            ContactMessage(
                name=name,
                email=email,
                phone="+233 24 000 0000",
                subject=subject,
                message=body,
                is_read=False,
            )
        )


def seed_database(reset=False):
    if reset:
        db.drop_all()
    db.create_all()
    if User.query.first():
        return False

    rng = random.Random(2026)
    today = date.today()

    admin = User(name="Nana Kwame Mensah", email="admin@kingsacademy.edu.gh", role="admin")
    admin.set_password("Admin@123")
    teacher = User(name="Akosua Boateng", email="teacher@kingsacademy.edu.gh", role="teacher")
    teacher.set_password("Teacher@123")
    db.session.add_all([admin, teacher])
    db.session.flush()

    staff_members = _seed_staff()
    admin.staff = staff_members[0]
    teacher.staff = staff_members[1]

    classes = _seed_classes(staff_members)
    _seed_subjects()
    terms, start_year = _seed_terms()
    students = _seed_students(classes, rng)

    _seed_fees(classes, terms, students, rng, admin.id)
    _seed_attendance(students, rng, admin.id)
    _seed_results(classes, students, terms, rng, admin.id)
    _seed_content(admin.id)

    db.session.commit()
    return True
