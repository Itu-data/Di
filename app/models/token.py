from datetime import datetime, timedelta
import secrets
from app import db


class APIToken(db.Model):
    __tablename__ = 'api_tokens'

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    last_used_at = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, default=True)

    def refresh(self, hours: int = 24) -> None:
        self.expires_at = datetime.utcnow() + timedelta(hours=hours)
        self.last_used_at = datetime.utcnow()

    @staticmethod
    def issue_for_user(user_id: int, hours: int = 24) -> "APIToken":
        token_value = secrets.token_hex(24)
        token = APIToken(
            token=token_value,
            user_id=user_id,
            expires_at=datetime.utcnow() + timedelta(hours=hours)
        )
        db.session.add(token)
        return token

    def as_dict(self) -> dict:
        return {
            'token': self.token,
            'user_id': self.user_id,
            'expires_at': self.expires_at.isoformat()
        }
