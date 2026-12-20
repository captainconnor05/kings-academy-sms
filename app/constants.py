LEVELS = [
    "Creche",
    "Nursery",
    "Kindergarten",
    "Lower Primary",
    "Upper Primary",
    "JHS",
]

CLASS_DEFINITIONS = [
    ("Creche", "Creche"),
    ("Nursery 1", "Nursery"),
    ("Nursery 2", "Nursery"),
    ("KG 1", "Kindergarten"),
    ("KG 2", "Kindergarten"),
    ("Primary 1", "Lower Primary"),
    ("Primary 2", "Lower Primary"),
    ("Primary 3", "Lower Primary"),
    ("Primary 4", "Upper Primary"),
    ("Primary 5", "Upper Primary"),
    ("Primary 6", "Upper Primary"),
    ("JHS 1", "JHS"),
    ("JHS 2", "JHS"),
    ("JHS 3", "JHS"),
]

ADMISSION_LEVELS = [name for name, _ in CLASS_DEFINITIONS]

SUBJECT_PRESETS = {
    "Creche": [
        ("Language & Literacy", "CRE-LIT"),
        ("Numeracy", "CRE-NUM"),
        ("Creative Arts", "CRE-ART"),
        ("Music & Movement", "CRE-MUS"),
    ],
    "Nursery": [
        ("Language & Literacy", "NUR-LIT"),
        ("Numeracy", "NUR-NUM"),
        ("Creative Arts", "NUR-ART"),
        ("Our World Our People", "NUR-OWP"),
    ],
    "Kindergarten": [
        ("Language & Literacy", "KG-LIT"),
        ("Numeracy", "KG-NUM"),
        ("Creative Arts", "KG-ART"),
        ("Our World Our People", "KG-OWP"),
    ],
    "Lower Primary": [
        ("English Language", "LP-ENG"),
        ("Mathematics", "LP-MATH"),
        ("Science", "LP-SCI"),
        ("Our World Our People", "LP-OWP"),
        ("Religious & Moral Education", "LP-RME"),
        ("Ghanaian Language", "LP-GHL"),
        ("Creative Arts", "LP-ART"),
        ("Physical Education", "LP-PE"),
    ],
    "Upper Primary": [
        ("English Language", "UP-ENG"),
        ("Mathematics", "UP-MATH"),
        ("Science", "UP-SCI"),
        ("Social Studies", "UP-SOC"),
        ("Religious & Moral Education", "UP-RME"),
        ("Ghanaian Language", "UP-GHL"),
        ("Computing", "UP-ICT"),
        ("Creative Arts", "UP-ART"),
        ("Physical Education", "UP-PE"),
    ],
    "JHS": [
        ("English Language", "JHS-ENG"),
        ("Mathematics", "JHS-MATH"),
        ("Integrated Science", "JHS-SCI"),
        ("Social Studies", "JHS-SOC"),
        ("Religious & Moral Education", "JHS-RME"),
        ("Ghanaian Language", "JHS-GHL"),
        ("Computing", "JHS-ICT"),
        ("Career Technology", "JHS-CAR"),
        ("Creative Arts & Design", "JHS-ART"),
        ("Physical Education", "JHS-PE"),
    ],
}

GENDERS = ["Male", "Female"]
STUDENT_STATUSES = ["Active", "Graduated", "Transferred", "Withdrawn"]
STAFF_POSITIONS = [
    "Headmaster",
    "Assistant Head",
    "Class Teacher",
    "Subject Teacher",
    "Caregiver",
    "Administrator",
    "Accountant",
    "Support Staff",
]
PORTAL_ROLE_CHOICES = [
    ("admin", "Administrator"),
    ("headmaster", "Headmaster"),
    ("assistant_head", "Assistant Headmaster"),
    ("accountant", "Accountant"),
    ("teacher", "Teacher"),
]
STAFF_ROLES = [role for role, _ in PORTAL_ROLE_CHOICES]
ROLE_LABELS = dict(PORTAL_ROLE_CHOICES)
VIEW_ALL_ROLES = {"admin", "headmaster", "assistant_head", "accountant"}
MANAGE_ROLES = {"admin", "headmaster"}
ACADEMIC_EDIT_ROLES = {"admin", "headmaster", "teacher"}
PAYMENT_METHODS = ["Cash", "Mobile Money", "Bank Transfer", "Cheque"]
ATTENDANCE_STATUSES = ["Present", "Absent", "Late", "Excused"]
ANNOUNCEMENT_CATEGORIES = ["News", "Event", "Announcement"]
APPLICATION_STATUSES = ["Pending", "Approved", "Rejected", "Enrolled"]
GALLERY_CATEGORIES = ["Campus", "Classroom", "Sports", "Arts", "Events"]

# Grade boundaries (lower bound inclusive) used for termly assessment.
GRADE_SCALE = [
    (80, "A", "Excellent"),
    (70, "B", "Very Good"),
    (60, "C", "Good"),
    (50, "D", "Credit"),
    (40, "E", "Pass"),
    (0, "F", "Needs Improvement"),
]
