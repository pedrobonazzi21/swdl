# =============================================================
#  SWDL — models/agenda.py
# =============================================================
from extensions import db
from datetime import datetime, date


class AgendaItem(db.Model):
    __tablename__ = 'agenda_items'

    id          = db.Column(db.Integer, primary_key=True)
    day         = db.Column(db.Integer, nullable=False)       # 1, 2 ou 3
    event_date  = db.Column(db.String(20))                    # "2025-06-14"
    start_time  = db.Column(db.String(10), nullable=False)    # "09:00"
    end_time    = db.Column(db.String(10))                     # "10:30"
    title       = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    location    = db.Column(db.String(120))
    # auto = calcula pelo horário | break | crisis | vote | award
    status      = db.Column(db.String(20), default='auto')
    committee   = db.Column(db.String(60))
    order       = db.Column(db.Integer, default=0)

    def compute_status(self):
        """
        Calcula status pelo horário atual.
        Só é relevante quando o evento está acontecendo hoje.
        """
        # Status manual forçado pelo admin
        if self.status in ('break', 'crisis', 'vote', 'award'):
            return self.status

        # Verifica se hoje é o dia do evento
        today = date.today().isoformat()
        if self.event_date and self.event_date != today:
            # Dia do evento já passou → tudo concluído
            if self.event_date < today:
                return 'done'
            # Dia do evento ainda não chegou → tudo como próximo
            return 'next'

        # Estamos no dia do evento — calcula pelo horário
        now_str = datetime.now().strftime('%H:%M')
        start   = self.start_time or '00:00'
        end     = self.end_time   or '23:59'

        if now_str >= end:
            return 'done'
        elif now_str >= start:
            return 'now'
        else:
            return 'next'

    def archive_status(self):
        """
        Status para modo arquivo (fora do dia do evento).
        Todos os itens ficam visíveis com o status original preservado.
        """
        if self.status in ('break', 'crisis', 'vote', 'award'):
            return self.status
        return 'archive'  # tag neutra para itens fora do evento

    def to_dict(self, mode='auto'):
        """
        mode='auto'    → detecta pelo calendário
        mode='live'    → força status em tempo real
        mode='archive' → mostra tudo sem status de horário
        """
        if mode == 'archive':
            status = self.archive_status()
        elif mode == 'live':
            status = self.compute_status()
        else:
            # auto: detecta se hoje é dia do evento
            today = date.today().isoformat()
            is_event_day = self.event_date and self.event_date == today
            if is_event_day:
                status = self.compute_status()
            elif self.event_date and self.event_date < today:
                status = 'done'
            else:
                status = self.compute_status()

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