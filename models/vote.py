# =============================================================
#  SWDL — models/vote.py
# =============================================================
from extensions import db
from datetime import datetime

class VoteSession(db.Model):
    __tablename__ = 'vote_sessions'

    id           = db.Column(db.Integer, primary_key=True)
    title        = db.Column(db.String(240), nullable=False)
    description  = db.Column(db.Text)
    committee    = db.Column(db.String(30), default='geral')
    status       = db.Column(db.String(20), default='open')  # open | closed
    duration_sec = db.Column(db.Integer, default=120)        
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    closed_at    = db.Column(db.DateTime)
    created_by   = db.Column(db.Integer, db.ForeignKey('users.id'))

    # Relacionamento síncrono com os votos
    votes = db.relationship('Vote', backref='session', lazy=True,
                            cascade='all, delete-orphan')

    def count(self):
        """Conta os votos por tipo."""
        favor     = sum(1 for v in self.votes if v.choice == 'favor')
        contra    = sum(1 for v in self.votes if v.choice == 'contra')
        abstencao = sum(1 for v in self.votes if v.choice == 'abstencao')
        return {
            'favor': favor,
            'contra': contra,
            'abstencao': abstencao,
            'total': favor + contra + abstencao
        }

    def vote_details(self):
        """Monta a lista de votos injetando os países dinamicamente sem import circular."""
        # Import local seguro: só existe enquanto esta função roda
        from models.delegation import Delegation

        details = []
        seen = set()
        
        for v in sorted(self.votes, key=lambda x: x.voted_at, reverse=True):
            if v.delegation_id not in seen:
                # Busca direta usando a infraestruturaORM estável do SQLAlchemy
                delegation = Delegation.query.filter_by(id=v.delegation_id).first()
                
                country_name = delegation.name if delegation else f"Delegação {v.delegation_id}"
                country_flag = getattr(delegation, 'flag', '🏳️') if delegation else '🏳️'

                details.append({
                    'id':            v.id,
                    'delegation_id': v.delegation_id,
                    'country':       country_name,
                    'flag':          country_flag,
                    'choice':        v.choice,
                    'voted_at':      v.voted_at.isoformat(),
                })
                seen.add(v.delegation_id)
        return details

    def to_dict(self):
        c = self.count()
        return {
            'id':           self.id,
            'title':        self.title,
            'description':  self.description,
            'committee':    self.committee if self.committee else 'geral',
            'status':       self.status,
            'duration_sec': self.duration_sec,
            'counts':       c,
            'votes':        self.vote_details(),
            'created_at':   self.created_at.isoformat() if self.created_at else '',
        }


class Vote(db.Model):
    __tablename__ = 'votes'

    id             = db.Column(db.Integer, primary_key=True)
    session_id     = db.Column(db.Integer, db.ForeignKey('vote_sessions.id'), nullable=False)
    delegation_id  = db.Column(db.Integer, db.ForeignKey('delegations.id'), nullable=False)
    choice         = db.Column(db.String(20), nullable=False)
    voted_at       = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint('session_id', 'delegation_id', name='one_vote_per_session'),
    )

    def to_dict(self):
        from models.delegation import Delegation
        delegation = Delegation.query.filter_by(id=self.delegation_id).first()
        
        country_name = delegation.name if delegation else f"Delegação {self.delegation_id}"
        country_flag = getattr(delegation, 'flag', '🏳️') if delegation else '🏳️'
        
        return {
            'id':            self.id,
            'session_id':    self.session_id,
            'delegation_id': self.delegation_id,
            'country':       country_name,
            'flag':          country_flag,
            'choice':        self.choice,
            'voted_at':      self.voted_at.isoformat()
        }