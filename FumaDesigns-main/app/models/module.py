from datetime import datetime
from app import db


class Module(db.Model):
    __tablename__ = 'modules'

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(30), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    semester = db.Column(db.String(20), nullable=True)
    credits = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    course = db.relationship(
        'Course',
        backref=db.backref('modules', lazy='dynamic', cascade='all, delete-orphan')
    )

    def __repr__(self) -> str:
        return f'<Module {self.code} - {self.name}>'
