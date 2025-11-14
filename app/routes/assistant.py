from flask import Blueprint, render_template, request, session
from flask_login import login_required, current_user

from app.utils.assistant import AssistantEngine

bp = Blueprint('assistant', __name__, url_prefix='/assistant')


def _history_key(user_id: int) -> str:
    return f'assistant_history_{user_id}'


@bp.route('/', methods=['GET', 'POST'])
@login_required
def index():
    unread_messages = current_user.get_unread_messages_count()
    engine = AssistantEngine(current_user)

    history_key = _history_key(current_user.id)
    history = session.get(history_key, [])

    if request.method == 'POST':
        prompt = request.form.get('prompt', '')
        result = engine.respond(prompt)
        dialogue = {
            'prompt': prompt,
            'answer': result['answer'],
            'insights': result.get('insights', [])
        }
        history.append(dialogue)
        history = history[-8:]
        session[history_key] = history

    return render_template(
        'assistant/index.html',
        unread_messages=unread_messages,
        history=history
    )
