from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime

from app import db
from app.models import Exam, Course, Registration, Message
from app.utils.decorators import permission_required

bp = Blueprint('faculty', __name__, url_prefix='/faculty')


@bp.route('/')
@login_required
@permission_required('manage_exams')
def dashboard():
    pending_approvals = Registration.query.filter_by(status='confirmed', faculty_approved=False).count()
    approved_today = Registration.query.filter(
        Registration.faculty_approved == True,
        func.date(Registration.faculty_approved_at) == func.current_date()
    ).count()
    upcoming_exams = Exam.query.filter(Exam.exam_date >= func.current_date()).order_by(Exam.exam_date.asc()).limit(5).all()
    return render_template('faculty/dashboard.html',
                           pending_approvals=pending_approvals,
                           approved_today=approved_today,
                           upcoming_exams=upcoming_exams)


@bp.route('/approvals', methods=['GET', 'POST'])
@login_required
@permission_required('manage_exams')
def approvals():
    if request.method == 'POST':
        registration_id = request.form.get('registration_id')
        action = request.form.get('action')
        comment = request.form.get('faculty_comment', '').strip()
        registration = Registration.query.get(registration_id)
        if not registration:
            flash('Registration not found.', 'danger')
            return redirect(url_for('faculty.approvals'))
        if action == 'approve':
            registration.mark_faculty_approved(comment)
            registration.status = 'approved'
            flash(f'Approved {registration.exam.course.name} for {registration.student.name}.', 'success')
        else:
            registration.mark_faculty_rejected(comment)
            flash(f'Returned registration for {registration.exam.course.name}.', 'warning')
        db.session.commit()
        return redirect(url_for('faculty.approvals'))
    pending = Registration.query.filter_by(status='confirmed', faculty_approved=False).order_by(Registration.confirmed_at.asc()).all()
    return render_template('faculty/approvals.html', pending=pending)


@bp.route('/exams', methods=['GET', 'POST'])
@login_required
@permission_required('manage_exams')
def manage_exams():
    courses = Course.query.order_by(Course.name.asc()).all()
    if request.method == 'POST':
        course_id = request.form.get('course_id')
        exam_date = request.form.get('exam_date')
        exam_time = request.form.get('exam_time')
        duration = int(request.form.get('duration_minutes') or 180)
        venue = request.form.get('venue', '').strip()
        academic_year = request.form.get('academic_year', '').strip()
        semester = request.form.get('semester', '').strip()
        max_students = int(request.form.get('max_students') or 100)
        
        if not all([course_id, exam_date, academic_year, semester]):
            flash('Course, exam date, academic year and semester are required.', 'warning')
            return redirect(url_for('faculty.manage_exams'))
        existing = Exam.query.filter_by(course_id=int(course_id), academic_year=academic_year, semester=semester).first()
        if existing:
            flash('An exam is already scheduled for this course and term.', 'danger')
            return redirect(url_for('faculty.manage_exams'))
        parsed_date = datetime.strptime(exam_date, '%Y-%m-%d').date()
        parsed_time = datetime.strptime(exam_time, '%H:%M').time() if exam_time else None
        exam = Exam(
            course_id=int(course_id),
            exam_date=parsed_date,
            exam_time=parsed_time,
            duration_minutes=duration,
            venue=venue,
            academic_year=academic_year,
            semester=semester,
            max_students=max_students,
            is_active=True
        )
        db.session.add(exam)
        db.session.commit()
        flash('Exam schedule created.', 'success')
        return redirect(url_for('faculty.manage_exams'))
    exams = Exam.query.order_by(Exam.exam_date.desc()).limit(20).all()
    return render_template('faculty/exams.html', courses=courses, exams=exams)


@bp.route('/tickets', methods=['GET', 'POST'])
@login_required
@permission_required('review_tickets')
def tickets():
    if request.method == 'POST':
        message_id = request.form.get('message_id')
        action = request.form.get('action', 'reply')
        body = (request.form.get('body') or '').strip()
        message = Message.query.get_or_404(message_id)
        if message.receiver_id != current_user.id and current_user.role != 'ADMIN':
            flash('This ticket is not assigned to you.', 'danger')
            return redirect(url_for('faculty.tickets'))

        if action == 'close':
            message.close_ticket()
            db.session.commit()
            flash('Ticket marked as closed.', 'info')
            return redirect(url_for('faculty.tickets'))

        if not body:
            flash('Reply cannot be empty.', 'warning')
            return redirect(url_for('faculty.tickets'))

        reply = Message(
            sender_id=current_user.id,
            receiver_id=message.sender_id,
            subject=f'RE: {message.subject}',
            body=body,
            parent_id=message.id,
            is_ticket=True,
            ticket_status='responded'
        )
        message.ticket_status = 'responded'
        message.refresh_activity()
        db.session.add(reply)
        db.session.commit()
        flash('Student has been updated.', 'success')
        return redirect(url_for('faculty.tickets'))

    tickets = Message.query.filter_by(is_ticket=True, receiver_id=current_user.id).order_by(Message.last_activity_at.desc()).limit(25).all()
    return render_template('faculty/tickets.html', tickets=tickets, Message=Message)
