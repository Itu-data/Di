from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user
from app import db
from app.models import Registration, Exam, Course, User
from app.utils.decorators import permission_required
import json

bp = Blueprint('ai_analytics', __name__, url_prefix='/analytics')

@bp.route('/')
@login_required
@permission_required('view_analytics')
def index():
    unread_messages = current_user.get_unread_messages_count()
    
    return render_template('ai_analytics/index.html',
                         unread_messages=unread_messages)

@bp.route('/api/registration-trends')
@login_required
@permission_required('view_analytics')
def registration_trends():
    from sqlalchemy import func
    from datetime import datetime, timedelta
    
    start_date = datetime.utcnow().date() - timedelta(days=13)
    trend_data = db.session.query(
        func.date(Registration.registered_at).label('date'),
        func.count(Registration.id).label('count')
    ).filter(
        Registration.registered_at >= start_date
    ).group_by(
        func.date(Registration.registered_at)
    ).all()
    
    counts = {item.date: item.count for item in trend_data}
    labels = []
    data = []
    for offset in range(14):
        current = start_date + timedelta(days=offset)
        labels.append(current.strftime('%d %b'))
        data.append(counts.get(current, 0))
    
    return jsonify({'labels': labels, 'data': data})

@bp.route('/api/popular-courses')
@login_required
@permission_required('view_analytics')
def popular_courses():
    from sqlalchemy import func
    
    popular = db.session.query(
        Course.name,
        func.count(Registration.id).label('registrations')
    ).join(
        Exam, Course.id == Exam.course_id
    ).join(
        Registration, Exam.id == Registration.exam_id
    ).filter(
        Registration.status == 'confirmed'
    ).group_by(
        Course.name
    ).order_by(
        func.count(Registration.id).desc()
    ).limit(6).all()
    
    labels = [item.name for item in popular]
    data = [item.registrations for item in popular]
    
    if not labels:
        labels = ['No data']
        data = [0]
    
    return jsonify({'labels': labels, 'data': data})

@bp.route('/api/predictions')
@login_required
@permission_required('view_analytics')
def predictions():
    try:
        from app.utils.ml_models import get_predictions
        predictions_data = get_predictions()
        return jsonify(predictions_data)
    except Exception as e:
        return jsonify({
            'error': str(e),
            'predictions': []
        })
