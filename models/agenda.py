# =============================================================
#  SWDL — models/agenda.py
# =============================================================
from extensions import db
from datetime import datetime


class AgendaItem(db.Model):
    __tablename__ = 'agenda_items'

    id          = db.Column(db.Integer, primary_key=True)
    day         = db.Column(db.Integer, nullable=False)
    start_time  = db.Column(db.String(10), nullable=False)  # "09:00"
    end_time    = db.Column(db.String(10))                   # "10:30"
    title       = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    location    = db.Column(db.String(120))
    # status manual: pode ser forçado pelo admin (break, crisis, vote)
    # se deixado como 'auto', o sistema calcula pelo horário
    status      = db.Column(db.String(20), default='auto')
    committee   = db.Column(db.String(60))
    order       = db.Column(db.Integer, default=0)
    # Data real do evento (ex: "2025-06-14") — opcional
    event_date  = db.Column(db.String(20))

    def compute_status(self):
        """Calcula status automaticamente pelo horário atual."""
        # Se admin forçou um status especial, respeita
        if self.status in ('break', 'crisis', 'vote'):
            return self.status

        now = datetime.now()
        now_str = now.strftime('%H:%M')

        # Compara apenas HH:MM
        start = self.start_time or '00:00'
        end   = self.end_time   or '23:59'

        if now_str >= end:
            return 'done'
        elif now_str >= start:
            return 'now'
        else:
            return 'next'

    def to_dict(self, auto_status=True):
        status = self.compute_status() if auto_status else self.status
        return {
            'id':          self.id,
            'day':         self.day,
            'start_time':  self.start_time,
            'end_time':    self.end_time,
            'title':       self.title,
            'description': self.description,
            'location':    self.location,
            'status':      status,
            'committee':   self.committee,
            'order':       self.order,
            'event_date':  self.event_date,
        }