from flask import Blueprint, render_template, request, redirect, url_for, flash, abort, session
from flask_login import login_required, current_user
from sqlalchemy import or_
from app import db
from app.models import Registration, Message, Course, Exam, User, Module
from app.utils.assistant import AssistantEngine
from app.utils.two_factor import generate_secret

bp = Blueprint('dashboard', __name__)


@bp.app_context_processor
def inject_dashboard_context():
    return {'greeting': get_greeting()}


@bp.route('/')
@login_required
def index():
    unread_messages = current_user.get_unread_messages_count()
    
    recent_registrations = Registration.query.filter(
        Registration.student_id == current_user.id,
        Registration.status.in_(['confirmed', 'approved'])
    ).order_by(Registration.registered_at.desc()).limit(5).all()
    
    return render_template(
        'dashboard/index.html',
        unread_messages=unread_messages,
        recent_registrations=recent_registrations
    )


@bp.route('/messages', methods=['GET', 'POST'])
@login_required
def messages():
    unread_messages = current_user.get_unread_messages_count()
    recipient_query = User.query.filter(User.id != current_user.id)
    
    if not current_user.has_permission('send_messages'):
        recipient_query = recipient_query.filter(User.role.in_(['FACULTY', 'ADMIN']))
    
    recipients = recipient_query.order_by(User.name.asc()).all()
    current_box = request.args.get('box', 'inbox')
    
    if request.method == 'POST':
        form_action = request.form.get('form_action', 'compose')
        if form_action == 'compose':
            subject = request.form.get('subject', '').strip()
            body = request.form.get('body', '').strip()
            receiver_id = request.form.get('receiver_id')
            
            if not recipients:
                flash('No recipients available for messaging yet.', 'warning')
                return redirect(url_for('dashboard.messages', box=current_box))
            
            if not subject or not body or not receiver_id:
                flash('Subject, recipient, and message body are required.', 'warning')
                return redirect(url_for('dashboard.messages', box=current_box))
            
            receiver = User.query.get(int(receiver_id))
            if not receiver:
                flash('Selected recipient does not exist.', 'danger')
                return redirect(url_for('dashboard.messages', box=current_box))
            
            message = Message(
                sender_id=current_user.id,
                receiver_id=receiver.id,
                subject=subject,
                body=body
            )
            db.session.add(message)
            db.session.commit()
            
            flash('Message sent successfully.', 'success')
            return redirect(url_for('dashboard.messages', box='sent'))
        elif form_action == 'reply':
            parent_id = request.form.get('parent_id')
            body = request.form.get('body', '').strip()
            if not parent_id or not body:
                flash('Reply message cannot be empty.', 'warning')
                return redirect(url_for('dashboard.messages', box=current_box, _anchor=f'msg-{parent_id}'))
            parent_message = Message.query.get(parent_id)
            if not parent_message or current_user.id not in {parent_message.sender_id, parent_message.receiver_id}:
                flash('Original message not found.', 'danger')
                return redirect(url_for('dashboard.messages', box=current_box))
            
            if parent_message.sender_id == current_user.id:
                receiver_id = parent_message.receiver_id
            else:
                receiver_id = parent_message.sender_id
            
            reply = Message(
                sender_id=current_user.id,
                receiver_id=receiver_id,
                subject=f"Re: {parent_message.subject}",
                body=body,
                parent_message=parent_message
            )
            db.session.add(reply)
            db.session.commit()
            flash('Reply sent.', 'success')
            return redirect(url_for('dashboard.messages', box='sent' if current_user.id == parent_message.sender_id else 'inbox', _anchor=f'msg-{parent_message.id}'))
    
    if current_box == 'sent':
        messages_list = current_user.sent_messages.order_by(Message.created_at.desc()).all()
    else:
        messages_list = current_user.received_messages.order_by(Message.created_at.desc()).all()
        unread_set = [msg for msg in messages_list if not msg.is_read]
        if unread_set:
            for msg in unread_set:
                msg.mark_as_read()
            db.session.commit()
            unread_messages = current_user.get_unread_messages_count()
    
    return render_template(
        'dashboard/messages.html',
        unread_messages=unread_messages,
        messages=messages_list,
        recipients=recipients,
        current_box=current_box
    )


@bp.route('/settings')
@login_required
def settings():
    unread_messages = current_user.get_unread_messages_count()
    pending_two_factor = session.get('pending_two_factor', False)
    return render_template('dashboard/settings.html',
                           unread_messages=unread_messages,
                           pending_two_factor=pending_two_factor)


@bp.route('/settings/password', methods=['POST'])
@login_required
def update_password():
    current_password = request.form.get('current_password', '')
    new_password = request.form.get('new_password', '')
    confirm_password = request.form.get('confirm_password', '')
    
    if not current_user.check_password(current_password):
        flash('Current password is incorrect.', 'danger')
        return redirect(url_for('dashboard.settings'))
    if new_password != confirm_password:
        flash('New passwords do not match.', 'danger')
        return redirect(url_for('dashboard.settings'))
    if len(new_password) < 6:
        flash('New password must be at least 6 characters long.', 'warning')
        return redirect(url_for('dashboard.settings'))
    
    current_user.set_password(new_password)
    db.session.commit()
    flash('Password updated successfully.', 'success')
    return redirect(url_for('dashboard.settings'))


@bp.route('/settings/two-factor', methods=['POST'])
@login_required
def manage_two_factor():
    action = request.form.get('action', 'init')
    if action == 'disable':
        current_user.disable_two_factor()
        db.session.commit()
        session.pop('pending_two_factor', None)
        flash('Two-factor authentication disabled.', 'info')
    elif action == 'verify':
        code = request.form.get('verification_code', '').strip()
        if current_user.verify_two_factor(code):
            db.session.commit()
            session.pop('pending_two_factor', None)
            flash('Two-factor authentication enabled.', 'success')
        else:
            flash('Invalid verification code. Please try again.', 'danger')
    else:
        phone = request.form.get('phone_number', '').strip()
        if not phone:
            flash('Please provide a mobile number to receive verification codes.', 'warning')
            return redirect(url_for('dashboard.settings'))
        code = current_user.initiate_two_factor(phone)
        db.session.commit()
        session['pending_two_factor'] = True
        flash(f'A verification code has been sent to {phone}. (Demo code: {code})', 'info')
    return redirect(url_for('dashboard.settings'))


@bp.route('/support', methods=['GET', 'POST'])
@login_required
def support():
    unread_messages = current_user.get_unread_messages_count()
    history_key = f'support_history_{current_user.id}'
    ai_history = session.get(history_key, [])
    tickets = current_user.sent_messages.filter(Message.subject.ilike('Support Ticket:%')).order_by(Message.created_at.desc()).limit(10).all()
    
    if request.method == 'POST':
        form_action = request.form.get('form_action', 'ticket')
        if form_action == 'ask_ai':
            prompt = request.form.get('prompt', '').strip()
            engine = AssistantEngine(current_user)
            result = engine.respond(prompt)
            entry = {
                'prompt': prompt,
                'answer': result['answer'],
                'insights': result.get('insights', [])
            }
            ai_history.append(entry)
            ai_history = ai_history[-6:]
            session[history_key] = ai_history
            return redirect(url_for('dashboard.support'))
        elif form_action == 'ticket':
            subject = request.form.get('subject', '').strip()
            body = request.form.get('message', '').strip()
            if not subject or not body:
                flash('Support subject and message are required.', 'warning')
                return redirect(url_for('dashboard.support'))
            
            recipients = User.query.filter(User.role.in_(['ADMIN', 'FACULTY'])).all()
            if not recipients:
                flash('No support staff available at the moment. Please try later.', 'danger')
                return redirect(url_for('dashboard.support'))
            
            for recipient in recipients:
                ticket_message = Message(
                    sender_id=current_user.id,
                    receiver_id=recipient.id,
                    subject=f'Support Ticket: {subject}',
                    body=body
                )
                db.session.add(ticket_message)
            db.session.commit()
            flash('Support ticket submitted. The team has been notified.', 'success')
            session[history_key] = ai_history
            return redirect(url_for('dashboard.support'))
    
    return render_template('dashboard/support.html',
                           unread_messages=unread_messages,
                           ai_history=ai_history,
                           tickets=tickets)


@bp.route('/calendar')
@login_required
def calendar():
    unread_messages = current_user.get_unread_messages_count()
    registrations = Registration.query.filter(
         student_id=current_user.id,
        Registration.status.in_(['confirmed', 'approved'])
    ).all()
    
    return render_template(
        'dashboard/calendar.html',
        unread_messages=unread_messages,
        registrations=registrations
    )


@bp.route('/search')
@login_required
def search():
    query = request.args.get('q', '').strip()
    unread_messages = current_user.get_unread_messages_count()
    course_results, module_results, exam_results, message_results = [], [], [], []
    
    if query:
        course_results = Course.query.filter(
            or_(
                Course.name.ilike(f'%{query}%'),
                Course.code.ilike(f'%{query}%'),
                Course.description.ilike(f'%{query}%')
            )
        ).all()
        
        module_results = Module.query.join(Course).filter(
            or_(
                Module.name.ilike(f'%{query}%'),
                Module.code.ilike(f'%{query}%'),
                Module.description.ilike(f'%{query}%'),
                Course.name.ilike(f'%{query}%')
            )
        ).all()
        
        exam_results = Exam.query.join(Course).filter(
            or_(
                Course.name.ilike(f'%{query}%'),
                Course.code.ilike(f'%{query}%'),
                Exam.academic_year.ilike(f'%{query}%'),
                Exam.semester.ilike(f'%{query}%'),
                Exam.venue.ilike(f'%{query}%')
            )
        ).all()
        
        message_results = current_user.received_messages.join(User, Message.sender_id == User.id).filter(
            or_(
                Message.subject.ilike(f'%{query}%'),
                Message.body.ilike(f'%{query}%'),
                User.name.ilike(f'%{query}%'),
                User.email.ilike(f'%{query}%')
            )
        ).order_by(Message.created_at.desc()).all()
    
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
        return "Good Morning"
    elif 12 <= hour < 17:
        return "Good Afternoon"
    else:
        return "Good Evening"
