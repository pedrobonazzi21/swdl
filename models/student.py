from extensions import db
from datetime import datetime
import uuid


class Student(db.Model):
    __tablename__ = 'students'

    id             = db.Column(db.Integer, primary_key=True)
    user_id        = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    global_id      = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    name           = db.Column(db.String(120), nullable=False)
    email          = db.Column(db.String(120), unique=True, nullable=False)

    delegation_id  = db.Column(db.Integer, db.ForeignKey('delegations.id'), nullable=True)

    certificate_url      = db.Column(db.String(500))
    certificate_released = db.Column(db.Boolean, default=False)
    certificate_hash     = db.Column(db.String(128), unique=True)

    read_only       = db.Column(db.Boolean, default=False)
    adapted_device  = db.Column(db.Boolean, default=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    convened    = db.Column(db.Boolean, default=False)

    user       = db.relationship('User', backref=db.backref('student_profile', uselist=False))
    delegation = db.relationship('Delegation', backref=db.backref('students', lazy=True))

    participations = db.relationship('ParticipationHistory', backref='student', lazy=True,
                                     cascade='all, delete-orphan',
                                     order_by='ParticipationHistory.year.desc()')

    def to_dict(self):
        return {
            'id': self.id,
            'global_id': self.global_id,
            'name': self.name,
            'email': self.email,
            'has_delegation': self.delegation_id is not None,
            'certificate_released': self.certificate_released,
            'read_only': self.read_only,
            'adapted_device': self.adapted_device,
        }

    def __repr__(self):
        return f'<Student {self.name} [{self.global_id[:8]}]>'
