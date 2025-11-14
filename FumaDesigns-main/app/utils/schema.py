from datetime import datetime

from sqlalchemy import inspect, text

from app import db


def _column_names(table_name: str) -> set:
    inspector = inspect(db.engine)
    return {column['name'] for column in inspector.get_columns(table_name)}


def _add_column(table_name: str, column_sql: str, default=None):
    db.session.execute(text(f'ALTER TABLE {table_name} ADD COLUMN {column_sql}'))
    if default is not None:
        db.session.execute(
            text(f'UPDATE {table_name} SET {column_sql.split()[0]} = :value WHERE {column_sql.split()[0]} IS NULL'),
            {'value': default}
        )
    db.session.commit()


def ensure_schema():
    """Apply lightweight schema adjustments for upgraded features without full migrations."""
    try:
        message_columns = _column_names('messages')
    except Exception:
        # Table does not exist yet
        db.create_all()
        message_columns = _column_names('messages')

    if 'parent_id' not in message_columns:
        _add_column('messages', 'parent_id INTEGER REFERENCES messages(id)')

    if 'is_ticket' not in message_columns:
        _add_column('messages', 'is_ticket BOOLEAN DEFAULT 0', default=0)

    if 'ticket_status' not in message_columns:
        _add_column("messages", "ticket_status VARCHAR(20) DEFAULT 'open'", default='open')

    if 'priority' not in message_columns:
        _add_column("messages", "priority VARCHAR(20) DEFAULT 'normal'", default='normal')

    if 'last_activity_at' not in message_columns:
        _add_column('messages', 'last_activity_at DATETIME DEFAULT CURRENT_TIMESTAMP', default=datetime.utcnow())

