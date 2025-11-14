from flask import Blueprint, render_template, redirect, url_for, request, flash, abort, session
from flask_login import login_required, current_user
from sqlalchemy import or_

from app import db
from app.models import Registration, Message, Course, Exam, User, Module
from app.utils.assistant import AssistantEngine
from app.utils.two_factor import provisioning_uri
from config import Config

bp = Blueprint('dashboard', __name__)


@bp.app_context_processor
def inject_dashboard_context():
    return {'greeting': get_greeting()}


@bp.route('/')
@login_required
def index():
    unread_messages = current_user.get_unread_messages_count()
    recent_registrations = Registration.query.filter_by(
        student_id=current_user.id,
        status='confirmed'
    ).order_by(Registration.registered_at.desc()).limit(5).all()
    trending_modules = Module.query.order_by(Module.created_at.desc()).limit(3).all()

    return render_template(
        'dashboard/index.html',
        unread_messages=unread_messages,
        recent_registrations=recent_registrations,
        trending_modules=trending_modules
    )


@bp.route('/messages', methods=['GET', 'POST'])
@login_required
def messages():
    unread_messages = current_user.get_unread_messages_count()
    recipient_query = User.query.filter(User.id != current_user.id)

    if not current_user.has_permission('send_messages'):
        recipient_query = recipient_query.filter(User.role.in_(['FACULTY', 'ADMIN']))

    recipients = recipient_query.order_by(User.name.asc()).all()

    if request.method == 'POST':
        subject = (request.form.get('subject') or '').strip()
        body = (request.form.get('body') or '').strip()
        receiver_id = request.form.get('receiver_id')
        parent_id = request.form.get('parent_id')
        is_ticket = request.form.get('is_ticket') == 'true'

        parent_message = None
        if parent_id:
            parent_message = Message.query.get(int(parent_id))
            if not parent_message or (current_user.id not in (parent_message.sender_id, parent_message.receiver_id)):
                flash('You cannot reply to this conversation.', 'danger')
                return redirect(url_for('dashboard.messages'))
            receiver_id = parent_message.sender_id if parent_message.sender_id != current_user.id else parent_message.receiver_id
            if not subject:
                subject = f"RE: {parent_message.subject}"
            is_ticket = parent_message.is_ticket

        if not receiver_id:
            flash('Please choose who you want to message.', 'warning')
            return redirect(url_for('dashboard.messages'))

        receiver = User.query.get(int(receiver_id))
        if not receiver:
            flash('Selected recipient does not exist.', 'danger')
            return redirect(url_for('dashboard.messages'))

        if not subject:
            subject = 'Message'
        if not body:
            flash('Message body cannot be empty.', 'warning')
            return redirect(url_for('dashboard.messages'))

        message = Message(
            sender_id=current_user.id,
            receiver_id=receiver.id,
            subject=subject,
            body=body,
            parent_id=parent_message.id if parent_message else None,
            is_ticket=is_ticket,
            ticket_status=parent_message.ticket_status if parent_message else 'open'
        )
        if parent_message and parent_message.is_ticket:
            if current_user.role in ('ADMIN', 'FACULTY'):
                parent_message.ticket_status = 'responded'
            else:
                parent_message.ticket_status = 'awaiting_support'
        db.session.add(message)
        db.session.commit()

        flash('Message sent successfully.', 'success')
        return redirect(url_for('dashboard.messages'))

    inbox_messages = current_user.received_messages.order_by(Message.created_at.desc()).all()
    sent_messages = current_user.sent_messages.order_by(Message.created_at.desc()).all()

    unread_items = [msg for msg in inbox_messages if not msg.is_read]
    if unread_items:
        for msg in unread_items:
            msg.mark_as_read()
        db.session.commit()
        unread_messages = current_user.get_unread_messages_count()

    return render_template(
        'dashboard/messages.html',
        unread_messages=unread_messages,
        inbox_messages=inbox_messages,
        sent_messages=sent_messages,
        recipients=recipients,
        Message=Message
    )


@bp.route('/messages/<int:message_id>/toggle', methods=['POST'])
@login_required
def toggle_message_state(message_id):
    message = Message.query.get_or_404(message_id)
    if message.receiver_id != current_user.id:
        abort(403)

    action = request.form.get('action', 'mark_read')
    if action == 'mark_unread':
        message.mark_as_unread()
    else:
        message.mark_as_read()
    db.session.commit()

    flash('Message status updated.', 'info')
    return redirect(url_for('dashboard.messages'))


@bp.route('/settings')
@login_required
def settings():
    unread_messages = current_user.get_unread_messages_count()
    new_two_factor_secret = session.pop('two_factor_setup_code', None)
    otp_demo_code = current_user.preview_two_factor_code()
    otp_uri = None
    if current_user.two_factor_enabled and current_user.two_factor_secret:
        otp_uri = provisioning_uri(current_user.two_factor_secret, current_user.email)
    return render_template(
        'dashboard/settings.html',
        unread_messages=unread_messages,
        new_two_factor_secret=new_two_factor_secret,
        otp_demo_code=otp_demo_code,
        otp_uri=otp_uri
    )


@bp.route('/settings/password', methods=['POST'])
@login_required
def update_password():
    current_password = request.form.get('current_password', '')
    new_password = request.form.get('new_password', '')
    confirm_password = request.form.get('confirm_password', '')

    if not current_user.check_password(current_password):
        flash('Current password is incorrect.', 'danger')
        return redirect(url_for('dashboard.settings'))

    if len(new_password) < 8:
        flash('New password must be at least 8 characters long.', 'warning')
        return redirect(url_for('dashboard.settings'))

    if new_password != confirm_password:
        flash('New password confirmation does not match.', 'warning')
        return redirect(url_for('dashboard.settings'))

    current_user.set_password(new_password)
    db.session.commit()
    flash('Password updated successfully.', 'success')
    return redirect(url_for('dashboard.settings'))


@bp.route('/settings/two-factor', methods=['POST'])
@login_required
def toggle_two_factor():
    action = request.form.get('action', 'enable')

    if action == 'disable':
        current_user.disable_two_factor()
        db.session.commit()
        flash('Two-factor authentication has been disabled.', 'info')
    else:
        secret = current_user.generate_two_factor_secret()
        db.session.commit()
        session['two_factor_setup_code'] = secret
        flash('Two-factor authentication enabled. Use the provided code for verification steps.', 'success')

    return redirect(url_for('dashboard.settings'))


@bp.route('/support', methods=['GET', 'POST'])
@login_required
def support():
    unread_messages = current_user.get_unread_messages_count()
    engine = AssistantEngine(current_user)
    history_key = f'support_history_{current_user.id}'
    history = session.get(history_key, [])

    if request.method == 'POST':
        form_type = request.form.get('form_type', 'ticket')

        if form_type == 'assistant':
            prompt = request.form.get('prompt', '')
            result = engine.respond(prompt)
            history.append({
                'prompt': prompt,
                'answer': result['answer'],
                'insights': result.get('insights', [])
            })
            history = history[-6:]
            session[history_key] = history
        else:
            subject = (request.form.get('subject') or '').strip()
            body = (request.form.get('body') or '').strip()

            if not subject or not body:
                flash('Subject and message are required to submit a support ticket.', 'warning')
                return redirect(url_for('dashboard.support'))

            support_team = User.query.filter(User.role.in_(['ADMIN', 'FACULTY'])).all()
            if not support_team:
                flash('No support staff available at the moment. Please try again later.', 'danger')
                return redirect(url_for('dashboard.support'))

            for staff in support_team:
                ticket = Message(
                    sender_id=current_user.id,
                    receiver_id=staff.id,
                    subject=subject,
                    body=body,
                    is_ticket=True,
                    ticket_status='open'
                )
                db.session.add(ticket)
            db.session.commit()
            flash('Support ticket submitted. You will receive responses in your inbox.', 'success')
            return redirect(url_for('dashboard.messages'))

    open_tickets = current_user.sent_messages.filter_by(is_ticket=True).order_by(Message.created_at.desc()).limit(5).all()

    return render_template(
        'dashboard/support.html',
        unread_messages=unread_messages,
        assistant_history=history,
        open_tickets=open_tickets
    )


@bp.route('/calendar')
@login_required
def calendar():
    unread_messages = current_user.get_unread_messages_count()
    registrations = Registration.query.filter_by(
        student_id=current_user.id,
        status='confirmed'
    ).all()

    return render_template(
        'dashboard/calendar.html',
        unread_messages=unread_messages,
        registrations=registrations
    )


@bp.route('/search')
@login_required
def search():
    query = (request.args.get('q') or '').strip()
    unread_messages = current_user.get_unread_messages_count()

    course_results = []
    module_results = []
    exam_results = []
    message_results = []

    if query:
        limit = Config.SEARCH_RESULT_LIMIT
        course_results = Course.query.filter(
            or_(
                Course.name.ilike(f'%{query}%'),
                Course.code.ilike(f'%{query}%'),
                Course.description.ilike(f'%{query}%')
            )
        ).limit(limit).all()

        module_results = Module.query.filter(
            or_(
                Module.name.ilike(f'%{query}%'),
                Module.code.ilike(f'%{query}%'),
                Module.description.ilike(f'%{query}%')
            )
        ).limit(limit).all()

        exam_results = Exam.query.join(Course).filter(
            or_(
                Course.name.ilike(f'%{query}%'),
                Course.code.ilike(f'%{query}%'),
                Exam.academic_year.ilike(f'%{query}%'),
                Exam.semester.ilike(f'%{query}%'),
                Exam.venue.ilike(f'%{query}%')
            )
        ).limit(limit).all()

        message_results = current_user.received_messages.filter(
            or_(
                Message.subject.ilike(f'%{query}%'),
                Message.body.ilike(f'%{query}%'),
                Message.sender.has(User.name.ilike(f'%{query}%'))
            )
        ).order_by(Message.created_at.desc()).limit(limit).all()

    return render_template(
        'dashboard/search.html',
        unread_messages=unread_messages,
        query=query,
        course_results=course_results,
        module_results=module_results,
        exam_results=exam_results,
        message_results=message_results
    )


def get_greeting():
    from datetime import datetime
    hour = datetime.now().hour

    if 5 <= hour < 12:
        return 'Good Morning'
    if 12 <= hour < 17:
        return 'Good Afternoon'
    return 'Good Evening'
