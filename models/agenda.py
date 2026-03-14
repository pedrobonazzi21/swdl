# =============================================================
#  SWDL — models/agenda.py
# =============================================================
from extensions import db
from datetime import datetime


class AgendaItem(db.Model):
    __tablename__ = 'agenda_items'

    id          = db.Column(db.Integer, primary_key=True)
    day         = db.Column(db.Integer, nullable=False)   # 1, 2 ou 3
    start_time  = db.Column(db.String(10), nullable=False) # "09:00"
    end_time    = db.Column(db.String(10))                 # "10:30"
    title       = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    location    = db.Column(db.String(120))
    # now | next | done | break | vote | crisis | open
    status      = db.Column(db.String(20), default='next')
    committee   = db.Column(db.String(60))
    order       = db.Column(db.Integer, default=0)

    def to_dict(self):
        return {
            'id':          self.id,
            'day':         self.day,
            'start_time':  self.start_time,
            'end_time':    self.end_time,
            'title':       self.title,
            'description': self.description,
            'location':    self.location,
            'status':      self.status,
            'committee':   self.committee,
            'order':       self.order,
        }
