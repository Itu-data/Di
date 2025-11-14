from datetime import datetime

from app import db


class Message(db.Model):
    __tablename__ = 'messages'

    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    receiver_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('messages.id'), nullable=True, index=True)
    subject = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False, index=True)
    is_ticket = db.Column(db.Boolean, default=False, index=True)
    ticket_status = db.Column(db.String(20), default='open', index=True)
    priority = db.Column(db.String(20), default='normal')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    read_at = db.Column(db.DateTime, nullable=True)
    last_activity_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    replies = db.relationship(
        'Message',
        backref=db.backref('parent_message', remote_side=[id]),
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = datetime.utcnow()
            self.last_activity_at = datetime.utcnow()

    def mark_as_unread(self):
        if self.is_read:
            self.is_read = False
            self.read_at = None
            self.last_activity_at = datetime.utcnow()

    def refresh_activity(self):
        self.last_activity_at = datetime.utcnow()

    def close_ticket(self):
        if self.is_ticket:
            self.ticket_status = 'closed'
            self.refresh_activity()

    def __repr__(self):
        sender = getattr(self, 'sender', None)
        receiver = getattr(self, 'receiver', None)
        return f'<Message {self.id} {sender.name if sender else "unknown"} → {receiver.name if receiver else "unknown"}>'
