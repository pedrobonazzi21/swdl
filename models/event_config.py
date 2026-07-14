from extensions import db

class EventConfig(db.Model):
    __tablename__ = 'event_config'

    id                = db.Column(db.Integer, primary_key=True)
    phase             = db.Column(db.String(10), nullable=False, default='pre')
    inscricoes_abertas = db.Column(db.Boolean, default=False)

    @classmethod
    def _ensure(cls):
        cfg = cls.query.first()
        if not cfg:
            cfg = cls(phase='pre', inscricoes_abertas=False)
            db.session.add(cfg)
            db.session.commit()
        return cfg

    @classmethod
    def get_phase(cls):
        return cls._ensure().phase

    @classmethod
    def set_phase(cls, phase):
        cfg = cls._ensure()
        cfg.phase = phase
        db.session.commit()

    @classmethod
    def get_inscricoes_abertas(cls):
        return cls._ensure().inscricoes_abertas

    @classmethod
    def set_inscricoes_abertas(cls, value):
        cfg = cls._ensure()
        cfg.inscricoes_abertas = value
        db.session.commit()
