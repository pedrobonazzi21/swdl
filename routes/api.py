# =============================================================
#  SWDL — routes/api.py
# =============================================================
import urllib.parse
from flask import Blueprint, jsonify, request
from models.news        import News
from models.agenda      import AgendaItem
from models.inscription import Inscription
from extensions import db
from datetime import datetime, date

api_bp = Blueprint('api', __name__)


# ── NOTÍCIAS ───────────────────────────────────────────────────
@api_bp.route('/noticias')
def api_news():
    category  = request.args.get('category')
    committee = request.args.get('committee')
    limit     = int(request.args.get('limit', 20))

    q = News.query.filter_by(published=True)
    if category:  q = q.filter_by(category=category)
    if committee: q = q.filter_by(committee=committee)
    news = q.order_by(News.created_at.desc()).limit(limit).all()
    return jsonify([n.to_dict() for n in news])


@api_bp.route('/noticias/<slug>')
def api_news_detail(slug):
    n = News.query.filter_by(slug=slug, published=True).first_or_404()
    d = n.to_dict()
    d['body'] = n.body
    return jsonify(d)


# ── AGENDA ─────────────────────────────────────────────────────
@api_bp.route('/agenda')
def api_agenda():
    day   = request.args.get('day', type=int)
    limit = int(request.args.get('limit', 50))
    mode  = request.args.get('mode', 'auto')

    q = AgendaItem.query.order_by(AgendaItem.day, AgendaItem.order, AgendaItem.start_time)
    if day: q = q.filter_by(day=day)
    items = q.limit(limit).all()

    # Detecta modo automaticamente pelo calendário
    if mode == 'auto' and items:
        today       = date.today().isoformat()
        event_dates = [i.event_date for i in items if i.event_date]
        if event_dates:
            is_event_day = today in event_dates
            event_past   = all(d < today for d in event_dates)
            if is_event_day:
                mode = 'live'
            elif event_past:
                mode = 'archive'
            else:
                mode = 'live'
        else:
            mode = 'live'

    return jsonify([i.to_dict(mode=mode) for i in items])


@api_bp.route('/agenda/agora')
def api_agenda_now():
    items   = AgendaItem.query.order_by(AgendaItem.order, AgendaItem.start_time).all()
    now_str = datetime.now().strftime('%H:%M')
    current = None
    next_item = None

    for item in items:
        status = item.compute_status()
        if status == 'now' and not current:
            current = item
        elif status == 'next' and not next_item:
            next_item = item

    return jsonify({
        'current': current.to_dict()   if current   else None,
        'next':    next_item.to_dict() if next_item else None,
        'now':     now_str,
    })


# ── INSCRIÇÃO ──────────────────────────────────────────────────
@api_bp.route('/inscricao', methods=['POST'])
def api_inscricao():
    data = request.get_json(silent=True) or request.form

    for field in ('name', 'email'):
        if not data.get(field):
            return jsonify({'ok': False, 'error': f'Campo {field} obrigatório.'}), 400

    ins = Inscription(
        name         = data['name'],
        email        = data['email'],
        phone        = data.get('phone', ''),
        grade        = data.get('grade', ''),
        partner_name = data.get('partner_name', ''),
        motivation   = data.get('motivation', ''),
        interests    = data.get('interests', ''),
        type         = data.get('type', 'delegate'),
    )
    db.session.add(ins)
    db.session.commit()
    return jsonify({'ok': True, 'id': ins.id}), 201


# ── STATUS (crisis banner) ─────────────────────────────────────
@api_bp.route('/status')
def api_status():
    crisis_news = News.query.filter_by(is_crisis=True, published=True)\
                            .order_by(News.created_at.desc()).first()
    return jsonify({
        'crisis_active':  crisis_news is not None,
        'crisis_message': crisis_news.title if crisis_news else None,
    })


# ── BANDEIRA ───────────────────────────────────────────────────
@api_bp.route('/bandeira')
def api_flag():
    country = request.args.get('country', '').strip()
    if not country:
        return jsonify({'ok': False, 'error': 'País obrigatório'}), 400

    import urllib.request, json as _json
    try:
        url = f'https://restcountries.com/v3.1/name/{urllib.parse.quote(country)}?fields=name,flags,cca2'
        req = urllib.request.urlopen(url, timeout=5)
        data = _json.loads(req.read())
        if data:
            return jsonify({
                'ok':       True,
                'flag_url': data[0]['flags']['png'],
                'name':     data[0]['name']['common'],
                'code':     data[0]['cca2'],
            })
    except Exception:
        pass
    return jsonify({'ok': False, 'error': 'País não encontrado'}), 404


# ── VOTAÇÕES ABERTAS ───────────────────────────────────────────
@api_bp.route('/votacoes/abertas')
def api_open_sessions():
    from flask_login import current_user
    from models.vote       import VoteSession, Vote
    from models.delegation import Delegation

    delegation    = None
    voted_ids     = set()

    if current_user.is_authenticated and current_user.role == 'delegate':
        delegation = Delegation.query.filter_by(user_id=current_user.id).first()
        if delegation:
            voted_ids = {v.session_id for v in Vote.query.filter_by(delegation_id=delegation.id).all()}

    open_sessions = VoteSession.query.filter_by(status='open').all()
    result = []
    for s in open_sessions:
        d = s.to_dict()
        d['already_voted'] = s.id in voted_ids
        result.append(d)
    return jsonify(result)


# ── TELÃO ──────────────────────────────────────────────────────
@api_bp.route('/telao/estado')
def api_telao_estado():
    from models.vote import VoteSession
    session = VoteSession.query.filter_by(status='open')\
                               .order_by(VoteSession.created_at.desc()).first()
    news    = News.query.filter_by(published=True)\
                        .order_by(News.created_at.desc()).limit(6).all()
    return jsonify({
        'session': session.to_dict() if session else None,
        'ticker':  [n.title for n in news],
    })


# ── PÁGINA PÚBLICA DE NOTÍCIA ──────────────────────────────────
@api_bp.route('/noticia/<slug>')
def public_news_page(slug):
    from flask import render_template
    n = News.query.filter_by(slug=slug, published=True).first_or_404()
    return render_template('public/news_detail.html', news=n)


# ── REORDENAÇÃO DA AGENDA (admin drag & drop) ─────────────────
@api_bp.route('/admin/agenda/reorder', methods=['POST'])
def agenda_reorder():
    from flask_login import current_user
    if not current_user.is_authenticated or not current_user.is_admin():
        return jsonify({'ok': False}), 403
    data  = request.get_json(silent=True) or {}
    items = data.get('items', [])
    for entry in items:
        item = AgendaItem.query.get(entry['id'])
        if item:
            item.order = entry['order']
    db.session.commit()
    return jsonify({'ok': True})