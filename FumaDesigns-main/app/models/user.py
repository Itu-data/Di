from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app import db, login_manager

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    student_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='STUDENT')
    phone_number = db.Column(db.String(20), nullable=True)
    gdpr_consent = db.Column(db.Boolean, default=False)
    gdpr_consent_date = db.Column(db.DateTime, nullable=True)
    deletion_requested = db.Column(db.Boolean, default=False)
    deletion_requested_date = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    two_factor_enabled = db.Column(db.Boolean, default=False)
    two_factor_secret = db.Column(db.String(32), nullable=True)

    registrations = db.relationship('Registration', backref='student', lazy='dynamic', cascade='all, delete-orphan')
    sent_messages = db.relationship('Message', foreign_keys='Message.sender_id', backref='sender', lazy='dynamic')
    received_messages = db.relationship('Message', foreign_keys='Message.receiver_id', backref='receiver', lazy='dynamic')
    api_tokens = db.relationship('APIToken', backref='user', lazy='dynamic', cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def has_permission(self, permission):
        from config import Config
        role_config = Config.ROLES.get(self.role, {})
        return permission in role_config.get('permissions', [])

    def get_unread_messages_count(self):
        return self.received_messages.filter_by(is_read=False).count()

    def issue_api_token(self, hours=24):
        from app.models.token import APIToken
        token = APIToken.issue_for_user(self.id, hours=hours)
        return token

    def revoke_api_token(self, token_value):
        token = self.api_tokens.filter_by(token=token_value, is_active=True).first()
        if token:
            token.is_active = False
            token.expires_at = datetime.utcnow()
            token.last_used_at = datetime.utcnow()
        return token

    def revoke_all_api_tokens(self):
        tokens = self.api_tokens.filter_by(is_active=True).all()
        for token in tokens:
            token.is_active = False
            token.expires_at = datetime.utcnow()
            token.last_used_at = datetime.utcnow()
        return tokens

    def generate_two_factor_secret(self):
        from app.utils.two_factor import generate_secret

        secret = generate_secret()
        self.two_factor_secret = secret
        self.two_factor_enabled = True
        return secret

    def disable_two_factor(self):
        self.two_factor_enabled = False
        self.two_factor_secret = None

    def verify_two_factor_code(self, code):
        if not self.two_factor_enabled or not self.two_factor_secret:
            return True
        from app.utils.two_factor import verify_code
        return verify_code(self.two_factor_secret, code)

    def preview_two_factor_code(self):
        """Return the current demo code so users can copy it without an authenticator app."""
        if not self.two_factor_secret:
            return None
        from app.utils.two_factor import generate_demo_code

        return generate_demo_code(self.two_factor_secret)

    def __repr__(self):
        return f'<User {self.email}>'
