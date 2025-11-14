# app/utils/seed_data.py
from datetime import datetime, timedelta
import random
import string

from app import db
from app.models import User, Department, Course, Exam, Module, Registration, Message
from config import Config


def _code_from_name(label: str) -> str:
    letters = ''.join(word[0] for word in label.split() if word)
    letters = letters.upper()[:4]
    return letters or ''.join(random.choices(string.ascii_uppercase, k=3))


BASOTHO_STUDENTS = [
    {
        'name': 'Thabo Mokoena',
        'email': 'thabo.mokoena@learn.ls',
        'student_id': 'LUCT2024-001',
        'phone': '+266 5801 2233',
        'location': 'Maseru'
    },
    {
        'name': 'Lerato Mohapi',
        'email': 'lerato.mohapi@learn.ls',
        'student_id': 'LUCT2024-002',
        'phone': '+266 5822 1099',
        'location': 'Leribe'
    },
    {
        'name': 'Palesa Motlatsi',
        'email': 'palesa.motlatsi@learn.ls',
        'student_id': 'LUCT2024-003',
        'phone': '+266 5899 5550',
        'location': 'Quthing'
    },
    {
        'name': 'Khotso Nkune',
        'email': 'khotso.nkune@learn.ls',
        'student_id': 'LUCT2024-004',
        'phone': '+266 5765 8890',
        'location': 'Mokhotlong'
    },
]


def seed_initial_data():
    """Bootstrap departments, courses, exams, users, and demo messages."""
    departments = _seed_departments()
    courses = _seed_courses(departments)
    _seed_modules(courses)
    exams = _seed_exams(courses)
    seed_default_users()
    students = _seed_students()
    _seed_registrations(students, exams)
    _seed_support_threads(students)


def _seed_departments():
    """Seed departments without duplicates (check by name)."""
    dept_cache = {}
    for name in Config.DEPARTMENTS:
        # Check for existing department by name
        dept = Department.query.filter_by(name=name).first()
        if not dept:
            code = _code_from_name(name)
            dept = Department(name=name, code=code)
            db.session.add(dept)
    db.session.commit()

    for dept in Department.query.all():
        dept_cache[dept.name] = dept
    return dept_cache


def _seed_courses(departments):
    course_cache = {}
    for dept_name, course_names in Config.COURSES.items():
        dept = departments.get(dept_name)
        if not dept:
            continue
        for course_name in course_names:
            # Avoid duplicate course names
            course = Course.query.filter_by(name=course_name).first()
            if not course:
                code = _code_from_name(course_name) + str(random.randint(100, 499))
                course = Course(
                    name=course_name,
                    code=code,
                    description=f'{course_name} tailored for Basotho learners.',
                    credits=random.choice([12, 15]),
                    department_id=dept.id
                )
                db.session.add(course)
            course_cache[course_name] = course
    db.session.commit()
    return course_cache


def _seed_modules(courses):
    descriptors = [
        'Practicum', 'Studio', 'Capstone', 'Innovation Lab', 'Foundations',
        'Infrastructure', 'Analytics', 'Policy & Ethics'
    ]
    for course in courses.values():
        if course.modules.count() >= 2:
            continue
        for descriptor in random.sample(descriptors, 2):
            module_name = f'{course.name} {descriptor}'
            code = f"{course.code[:4]}-{descriptor[:3].upper()}"
            if Module.query.filter_by(code=code).first():
                continue
            module = Module(
                course_id=course.id,
                name=module_name,
                code=code,
                description=f'Hands-on {descriptor.lower()} work for {course.name}.',
                semester=random.choice(['Winter', 'Spring']),
                credits=random.choice([3, 4])
            )
            db.session.add(module)
    db.session.commit()


def _seed_exams(courses):
    exams = []
    base_date = datetime.utcnow().date() + timedelta(days=10)
    venues_cycle = Config.DEFAULT_VENUES
    for index, course in enumerate(courses.values()):
        exam = Exam.query.filter_by(course_id=course.id, academic_year='2024/2025', semester='Winter').first()
        if exam:
            exams.append(exam)
            continue
        exam = Exam(
            course_id=course.id,
            exam_date=base_date + timedelta(days=index * 3),
            exam_time=datetime.utcnow().time().replace(hour=9, minute=0, second=0, microsecond=0),     
            duration_minutes=180,
            venue=venues_cycle[index % len(venues_cycle)],
            academic_year='2024/2025',
            semester='Winter',
            max_students=60,
            is_active=True
        )
        db.session.add(exam)
        exams.append(exam)
    db.session.commit()
    return exams


def seed_default_users():
    """Ensure at least one admin and one faculty member exist."""
    admin = User.query.filter_by(role='ADMIN').first()
    if not admin:
        admin = User(
            name='Mpho Ralebitso',
            email=Config.ADMIN_EMAIL,
            student_id='ADMIN-001',
            phone_number='+266 5800 9900',
            role='ADMIN',
            gdpr_consent=True,
            gdpr_consent_date=datetime.utcnow()
        )
        admin.set_password(Config.ADMIN_PASSWORD)
        db.session.add(admin)

    faculty = User.query.filter_by(role='FACULTY').first()
    if not faculty:
        faculty = User(
            name='Boitumelo Nthunya',
            email=Config.FACULTY_EMAIL,
            student_id='FAC-001',
            phone_number='+266 5888 7765',
            role='FACULTY',
            gdpr_consent=True,
            gdpr_consent_date=datetime.utcnow()
        )
        faculty.set_password(Config.FACULTY_PASSWORD)
        db.session.add(faculty)

    db.session.commit()


def _seed_students():
    students = []
    for profile in BASOTHO_STUDENTS:
        user = User.query.filter_by(email=profile['email']).first()
        if not user:
            user = User(
                name=profile['name'],
                email=profile['email'],
                student_id=profile['student_id'],
                phone_number=profile['phone'],
                role='STUDENT',
                gdpr_consent=True,
                gdpr_consent_date=datetime.utcnow()
            )
            user.set_password('Lesotho@123')
            db.session.add(user)
            db.session.flush()
        students.append(user)
    db.session.commit()
    return students


def _seed_registrations(students, exams):
    if not exams:
        return
    for student in students:
        existing = Registration.query.filter_by(student_id=student.id).count()
        if existing:
            continue
        for exam in random.sample(exams, min(2, len(exams))):
            registration = Registration(
                student_id=student.id,
                exam_id=exam.id,
                status='confirmed',
                confirmation_code=''.join(random.choices(string.digits, k=6)),
                confirmed_at=datetime.utcnow()
            )
            registration.blockchain_hash = f'HASH-{registration.confirmation_code}'
            db.session.add(registration)
    db.session.commit()


def _seed_support_threads(students):
    admin = User.query.filter_by(role='ADMIN').first()
    if not admin:
        return
    for student in students[:2]:
        existing = Message.query.filter_by(sender_id=student.id, is_ticket=True).first()
        if existing:
            continue
        ticket = Message(
            sender_id=student.id,
            receiver_id=admin.id,
            subject='Support Ticket: Exam venue clarification',
            body=f'Ke {student.name}. Can you confirm the venue for my next exam?',
            is_ticket=True,
            ticket_status='awaiting_support'
        )
        db.session.add(ticket)
        db.session.flush()

        reply = Message(
            sender_id=admin.id,
            receiver_id=student.id,
            subject=f'RE: {ticket.subject}',
            body='Re tla u romella sms ka lintlha tsa sebaka. Expect details shortly.',
            parent_id=ticket.id,
            is_ticket=True,
            ticket_status='responded'
        )
        ticket.ticket_status = 'responded'
        db.session.add(reply)
    db.session.commit()
