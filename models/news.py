# =============================================================
#  SWDL — models/news.py
# =============================================================
from extensions import db
from datetime import datetime


class News(db.Model):
    __tablename__ = 'news'

    id         = db.Column(db.Integer, primary_key=True)
    title      = db.Column(db.String(240), nullable=False)
    body       = db.Column(db.Text, nullable=False)
    # crise | oficial | imprensa | votacao
    category   = db.Column(db.String(30), default='oficial')
    # cs | mma | dhr | ecosoc | disec | oms | geral
    committee  = db.Column(db.String(30), default='geral')
    image_url  = db.Column(db.String(300))
    is_crisis  = db.Column(db.Boolean, default=False)
    published  = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    author_id  = db.Column(db.Integer, db.ForeignKey('users.id'))
    author     = db.relationship('User', backref='news')

    def time_ago(self):
        delta = datetime.utcnow() - self.created_at
        s = int(delta.total_seconds())
        if s < 60:      return 'agora mesmo'
        if s < 3600:    return f'há {s//60} min'
        if s < 86400:   return f'há {s//3600}h'
        return self.created_at.strftime('%d/%m/%Y')

    def __repr__(self):
        return f'<News {self.id}: {self.title[:40]}>'
