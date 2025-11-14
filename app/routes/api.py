from datetime import datetime
from functools import wraps

from flask import Blueprint, jsonify, request, g

from app import db
from app.models import (
    User,
    Exam,
    Registration,
    Course,
    Department,
    Module,
    Message,
    APIToken
)
from app.utils.blockchain import BlockchainManager
from app.utils.assistant import AssistantEngine
from config import Config

bp = Blueprint('api', __name__, url_prefix='/api/v1')


def _extract_bearer_token(header_value: str) -> str:
    if not header_value:
        return ''
    parts = header_value.split()
    if len(parts) == 2 and parts[0].lower() == 'bearer':
        return parts[1]
    return ''


def token_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get('Authorization', '')
        token_value = _extract_bearer_token(auth_header)
        if not token_value:
            return jsonify({'error': 'Authorization token missing'}), 401

        token = APIToken.query.filter_by(token=token_value, is_active=True).first()
        if not token:
            return jsonify({'error': 'Invalid or expired token'}), 401
        if token.expires_at < datetime.utcnow():
            token.is_active = False
            db.session.commit()
            return jsonify({'error': 'Token expired'}), 401

        token.last_used_at = datetime.utcnow()
        db.session.commit()

        g.api_user = token.user
        g.api_token = token
        return func(*args, **kwargs)

    return wrapper


@bp.route('/auth/login', methods=['POST'])
def login():
    payload = request.get_json(silent=True) or {}
    email = payload.get('email', '').strip().lower()
    password = payload.get('password', '')

    if not email or not password:
        return jsonify({'error': 'Email and password are required.'}), 400

    user = User.query.filter_by(email=email).first()
    if user is None or not user.check_password(password):
        return jsonify({'error': 'Invalid credentials.'}), 401

    token = user.issue_api_token(hours=72)
    db.session.commit()

    return jsonify({
        'token': token.token,
        'expires_at': token.expires_at.isoformat(),
        'user': {
            'id': user.id,
            'name': user.name,
            'email': user.email,
            'student_id': user.student_id,
            'role': user.role
        }
    })


@bp.route('/auth/logout', methods=['POST'])
@token_required
def logout():
    token = g.api_token
    token.is_active = False
    token.expires_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'message': 'Logged out successfully.'})


@bp.route('/profile', methods=['GET'])
@token_required
def profile():
    user = g.api_user
    return jsonify({
        'id': user.id,
        'name': user.name,
        'email': user.email,
        'student_id': user.student_id,
        'role': user.role,
        'phone_number': user.phone_number,
        'two_factor_enabled': user.two_factor_enabled,
        'permissions': Config.ROLES.get(user.role, {}).get('permissions', [])
    })


@bp.route('/departments', methods=['GET'])
@token_required
def departments():
    data = [
        {
            'id': dept.id,
            'name': dept.name,
            'code': dept.code
        }
        for dept in Department.query.order_by(Department.name.asc()).all()
    ]
    return jsonify({'departments': data})


@bp.route('/courses', methods=['GET'])
@token_required
def courses():
    department_id = request.args.get('department_id', type=int)
    query = Course.query
    if department_id:
        query = query.filter_by(department_id=department_id)
    data = [
        {
            'id': course.id,
            'name': course.name,
            'code': course.code,
            'description': course.description,
            'credits': course.credits,
            'department_id': course.department_id
        }
        for course in query.order_by(Course.name.asc()).all()
    ]
    return jsonify({'courses': data})


@bp.route('/modules', methods=['GET'])
@token_required
def modules():
    course_id = request.args.get('course_id', type=int)
    query = Module.query
    if course_id:
        query = query.filter_by(course_id=course_id)
    data = [
        {
            'id': module.id,
            'name': module.name,
            'code': module.code,
            'description': module.description,
            'credits': module.credits,
            'semester': module.semester,
            'course_id': module.course_id
        }
        for module in query.order_by(Module.created_at.desc()).all()
    ]
    return jsonify({'modules': data})


@bp.route('/exams', methods=['GET'])
@token_required
def exams():
    course_id = request.args.get('course_id', type=int)
    query = Exam.query.filter_by(is_active=True)
    if course_id:
        query = query.filter_by(course_id=course_id)
    data = [
        {
            'id': exam.id,
            'course_id': exam.course_id,
            'course_name': exam.course.name,
            'exam_date': exam.exam_date.isoformat(),
            'exam_time': exam.exam_time.isoformat() if exam.exam_time else None,
            'duration_minutes': exam.duration_minutes,
            'venue': exam.venue,
            'academic_year': exam.academic_year,
            'semester': exam.semester,
            'max_students': exam.max_students,
            'registered': exam.get_registered_count()
        }
        for exam in query.order_by(Exam.exam_date.asc()).all()
    ]
    return jsonify({'exams': data})


@bp.route('/exams/register', methods=['POST'])
@token_required
def register_exam():
    user = g.api_user
    if user.role in ('ADMIN', 'FACULTY'):
        return jsonify({'error': 'Administrators cannot register for exams.'}), 403

    payload = request.get_json(silent=True) or {}
    exam_id = payload.get('exam_id')
    if not exam_id:
        return jsonify({'error': 'exam_id is required.'}), 400

    exam = Exam.query.get(exam_id)
    if not exam or not exam.is_active:
        return jsonify({'error': 'Exam not available.'}), 404
    if exam.is_full():
        return jsonify({'error': 'Exam capacity has been reached.'}), 409

    existing = Registration.query.filter_by(student_id=user.id, exam_id=exam.id).first()
    if existing:
        return jsonify({'error': 'You are already registered for this exam.', 'registration_id': existing.id}), 409

    registration = Registration(student_id=user.id, exam_id=exam.id, status='pending')
    registration.confirmation_code = registration.generate_confirmation_code()
    db.session.add(registration)
    db.session.flush()

    blockchain_data = {
        'registration_id': registration.id,
        'student_id': user.student_id,
        'student_name': user.name,
        'course_code': exam.course.code,
        'course_name': exam.course.name,
        'exam_date': str(exam.exam_date),
        'confirmation_code': registration.confirmation_code,
        'timestamp': datetime.utcnow().isoformat()
    }
    block = BlockchainManager.add_block(blockchain_data, record_type='registration_api')
    registration.blockchain_hash = block.current_hash

    db.session.commit()

    return jsonify({
        'message': 'Registration created. Confirm with the code sent in-app.',
        'registration': {
            'id': registration.id,
            'status': registration.status,
            'confirmation_code': registration.confirmation_code,
            'exam_id': exam.id,
            'blockchain_hash': registration.blockchain_hash,
            'faculty_approved': registration.faculty_approved
        }
    }), 201


@bp.route('/messages', methods=['GET'])
@token_required
def messages():
    user = g.api_user
    box = request.args.get('box', 'inbox')
    query = user.received_messages if box == 'inbox' else user.sent_messages
    data = [
        {
            'id': msg.id,
            'subject': msg.subject,
            'body': msg.body,
            'is_read': msg.is_read,
            'sender_id': msg.sender_id,
            'sender_name': msg.sender.name,
            'receiver_id': msg.receiver_id,
            'receiver_name': msg.receiver.name,
            'created_at': msg.created_at.isoformat()
        }
        for msg in query.order_by(Message.created_at.desc()).limit(100).all()
    ]
    return jsonify({'messages': data})


@bp.route('/messages', methods=['POST'])
@token_required
def send_message():
    user = g.api_user
    payload = request.get_json(silent=True) or {}
    receiver_id = payload.get('receiver_id')
    subject = (payload.get('subject') or '').strip()
    body = (payload.get('body') or '').strip()

    if not receiver_id or not subject or not body:
        return jsonify({'error': 'receiver_id, subject, and body are required.'}), 400

    receiver = User.query.get(receiver_id)
    if not receiver:
        return jsonify({'error': 'Recipient not found.'}), 404

    message = Message(
        sender_id=user.id,
        receiver_id=receiver.id,
        subject=subject,
        body=body
    )
    db.session.add(message)
    db.session.commit()

    return jsonify({'message': 'Message sent successfully.', 'id': message.id}), 201


@bp.route('/assistant', methods=['POST'])
@token_required
def assistant():
    payload = request.get_json(silent=True) or {}
    prompt = payload.get('prompt', '')
    engine = AssistantEngine(g.api_user)
    result = engine.respond(prompt)
    return jsonify(result)
