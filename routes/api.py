# =============================================================
#  SWDL — routes/api.py
#  API JSON consumida pelo front-end estático
# =============================================================
from flask import Blueprint, jsonify, request
from models.news        import News
from models.agenda      import AgendaItem
from models.inscription import Inscription
from extensions import db
from datetime import datetime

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

    return jsonify([{
        'id':        n.id,
        'title':     n.title,
        'body':      n.body,
        'category':  n.category,
        'committee': n.committee,
        'is_crisis': n.is_crisis,
        'image_url': n.image_url,
        'time_ago':  n.time_ago(),
        'created_at': n.created_at.isoformat(),
    } for n in news])


# ── AGENDA ─────────────────────────────────────────────────────
@api_bp.route('/agenda')
def api_agenda():
    day = request.args.get('day', type=int)
    q   = AgendaItem.query
    if day: q = q.filter_by(day=day)
    items = q.order_by(AgendaItem.day, AgendaItem.order,
                       AgendaItem.start_time).all()
    return jsonify([i.to_dict() for i in items])


@api_bp.route('/agenda/agora')
def api_agenda_now():
    """Retorna a atividade atual e a próxima — usado pelo telão e card 'Agora'."""
    current = AgendaItem.query.filter_by(status='now').first()
    next_items = AgendaItem.query.filter_by(status='next').order_by(
                 AgendaItem.order).all()
    next_item = next_items[0] if next_items else None

    return jsonify({
        'current': current.to_dict() if current else None,
        'next':    next_item.to_dict() if next_item else None,
    })


# ── INSCRIÇÃO (POST público) ───────────────────────────────────
@api_bp.route('/inscricao', methods=['POST'])
def api_inscricao():
    data = request.get_json(silent=True) or request.form

    required = ('name', 'email')
    for field in required:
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


# ── STATUS DO EVENTO (crisis banner) ──────────────────────────
@api_bp.route('/status')
def api_status():
    """Retorna o estado global do evento para o front-end."""
    crisis_news = News.query.filter_by(is_crisis=True, published=True)\
                            .order_by(News.created_at.desc()).first()
    return jsonify({
        'crisis_active':  crisis_news is not None,
        'crisis_message': crisis_news.title if crisis_news else None,
    })


# ── BUSCA DE BANDEIRA (proxy para restcountries) ───────────────
@api_bp.route('/bandeira')
def api_flag():
    """Busca URL da bandeira pelo nome do país via restcountries.com"""
    country = request.args.get('country', '').strip()
    if not country:
        return jsonify({'ok': False, 'error': 'País obrigatório'}), 400

    import urllib.request, json as _json
    try:
        url = f'https://restcountries.com/v3.1/name/{urllib.parse.quote(country)}?fields=name,flags,cca2'
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        response = urllib.request.urlopen(req, timeout=5)
        data = _json.loads(response.read())
        if data:
            return jsonify({
                'ok':      True,
                'flag_url': data[0]['flags']['png'],
                'name':    data[0]['name']['common'],
                'code':    data[0]['cca2'],
            })
    except Exception as e:
        print(f"[API BANDEIRA ERRO] País: {country} - Erro: {e}")

    return jsonify({'ok': False, 'error': 'País não encontrado'}), 404


import urllib.parse