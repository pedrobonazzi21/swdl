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

    # Relacionamento nativo com os votos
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
        details = []
        seen = set()
        for v in sorted(self.votes, key=lambda x: x.voted_at, reverse=True):
            if v.delegation_id not in seen:
                # Usando o relacionamento direto estabelecido na classe Vote
                country_name = v.delegation.name if v.delegation else f"Delegação {v.delegation_id}"
                country_flag = getattr(v.delegation, 'flag', '🏳️') if v.delegation else '🏳️'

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

    # ESTA LINHA RESOLVE O ERRO 500: Define a relação sem precisar importar o arquivo delegation.py
    delegation     = db.relationship('Delegation', foreign_keys=[delegation_id], backref='votes_list', lazy=True)

    __table_args__ = (
        db.UniqueConstraint('session_id', 'delegation_id', name='one_vote_per_session'),
    )

    def to_dict(self):
        country_name = self.delegation.name if self.delegation else f"Delegação {self.delegation_id}"
        country_flag = getattr(self.delegation, 'flag', '🏳️') if self.delegation else '🏳️'
        return {
            'id':            self.id,
            'session_id':    self.session_id,
            'delegation_id': self.delegation_id,
            'country':       country_name,
            'flag':          country_flag,
            'choice':        self.choice,
            'voted_at':      self.voted_at.isoformat()
        }