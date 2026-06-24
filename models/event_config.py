from extensions import db

class EventConfig(db.Model):
    __tablename__ = 'event_config'

    id    = db.Column(db.Integer, primary_key=True)
    phase = db.Column(db.String(10), nullable=False, default='pre')

    @classmethod
    def get_phase(cls):
        cfg = cls.query.first()
        if not cfg:
            cfg = cls(phase='pre')
            db.session.add(cfg)
            db.session.commit()
        return cfg.phase

    @classmethod
    def set_phase(cls, phase):
        cfg = cls.query.first()
        if not cfg:
            cfg = cls(phase=phase)
            db.session.add(cfg)
        else:
            cfg.phase = phase
        db.session.commit()
