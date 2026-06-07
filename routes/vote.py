# =============================================================
#  SWDL — routes/vote.py
#  Sistema de votação em tempo real via WebSocket
# =============================================================
from flask import (Blueprint, render_template, redirect, url_for,
                   flash, request, jsonify)
from flask_login import login_required, current_user
from flask_socketio import emit, join_room
from extensions import db, socketio
from models.vote       import VoteSession, Vote
from models.delegation import Delegation
from datetime import datetime

# DEFINIÇÃO ÚNICA DO BLUEPRINT
vote_bp = Blueprint('vote', __name__)

def _broadcast_results(session_id):
    """Emite os resultados atualizados para todos os clientes."""
    session = VoteSession.query.get(session_id)
    if session:
        data = session.to_dict()
        socketio.emit('vote_update', data, room=f'session_{session_id}')
        socketio.emit('vote_update', data, room='admin')
        socketio.emit('vote_update', data, room='telao')

# ══════════════════════════════════════════════════════════════
#  TELÃO
# ══════════════════════════════════════════════════════════════
@vote_bp.route('/telao')
def telao():
    return render_template('telao.html')

# ══════════════════════════════════════════════════════════════
#  ADMIN — gerenciar sessões de votação
# ══════════════════════════════════════════════════════════════

@vote_bp.route('/admin/votacoes')
@login_required
def vote_list():
    if not current_user.is_admin():
        return redirect(url_for('auth.login'))
    sessions = VoteSession.query.order_by(VoteSession.created_at.desc()).all()
    return render_template('admin/vote_list.html', sessions=sessions)

@vote_bp.route('/admin/votacoes/nova', methods=['GET', 'POST'])
@login_required
def vote_create():
    if not current_user.is_admin():
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        session = VoteSession(
            title        = request.form['title'],
            description  = request.form.get('description', ''),
            committee    = request.form.get('committee', 'geral'),
            duration_sec = int(request.form.get('duration_sec', 120)),
            status       = 'open',
            created_by   = current_user.id,
        )
        db.session.add(session)
        db.session.commit()
        data = session.to_dict()
        socketio.emit('vote_opened', data, room='all_delegates')
        socketio.emit('vote_opened', data, room='telao')
        flash(f'Votação "{session.title}" aberta!', 'success')
        return redirect(url_for('vote.vote_list'))

    return render_template('admin/vote_form.html', session=None)

@vote_bp.route('/admin/votacoes/<int:id>/fechar', methods=['POST'])
@login_required
def vote_close(id):
    if not current_user.is_admin():
        return redirect(url_for('auth.login'))

    session = VoteSession.query.get_or_404(id)
    session.status    = 'closed'
    session.closed_at = datetime.utcnow()
    db.session.commit()
    data = session.to_dict()
    socketio.emit('vote_closed', data, room='all_delegates')
    socketio.emit('vote_closed', data, room='admin')
    socketio.emit('vote_closed', data, room='telao')
    flash(f'Votação "{session.title}" encerrada.', 'info')
    return redirect(url_for('vote.vote_list'))

@vote_bp.route('/admin/votacoes/<int:id>/deletar', methods=['POST'])
@login_required
def vote_delete(id):
    if not current_user.is_admin():
        return redirect(url_for('auth.login'))
    session = VoteSession.query.get_or_404(id)
    db.session.delete(session)
    db.session.commit()
    flash('Votação removida.', 'info')
    return redirect(url_for('vote.vote_list'))

@vote_bp.route('/admin/votacoes/<int:id>/resultados')
@login_required
def vote_results(id):
    if not current_user.is_admin():
        return redirect(url_for('auth.login'))
    session = VoteSession.query.get_or_404(id)
    votes   = Vote.query.filter_by(session_id=id).all()
    vote_details = []
    for v in votes:
        deleg = Delegation.query.get(v.delegation_id)
        vote_details.append({
            'country':  deleg.country if deleg else '?',
            'flag':     deleg.country_flag if deleg else '',
            'flag_url': deleg.flag_url if deleg else '',
            'choice':   v.choice,
            'voted_at': v.voted_at,
        })
    return render_template('admin/vote_results.html', session=session, vote_details=vote_details)

# ══════════════════════════════════════════════════════════════
#  DELEGADO E API
# ══════════════════════════════════════════════════════════════

@vote_bp.route('/delegado/votar')
@login_required
def delegate_vote_page():
    if current_user.role != 'delegate': return redirect(url_for('auth.delegate_login'))
    delegation    = Delegation.query.filter_by(user_id=current_user.id).first()
    open_sessions = VoteSession.query.filter_by(status='open').all()
    voted_ids = {v.session_id for v in Vote.query.filter_by(delegation_id=delegation.id).all()} if delegation else set()
    return render_template('delegate/vote_page.html', delegation=delegation, open_sessions=open_sessions, voted_ids=voted_ids)

@vote_bp.route('/api/votar', methods=['POST'])
@login_required
def api_submit_vote():
    if current_user.role != 'delegate': return jsonify({'ok': False}), 403
    data = request.get_json() or {}
    session_id = data.get('session_id')
    choice = data.get('choice')
    if choice not in ('favor', 'contra', 'abstencao'): return jsonify({'ok': False}), 400
    delegation = Delegation.query.filter_by(user_id=current_user.id).first()
    vote_session = VoteSession.query.get(session_id)
    if not vote_session or vote_session.status != 'open': return jsonify({'ok': False}), 400
    if Vote.query.filter_by(session_id=session_id, delegation_id=delegation.id).first(): return jsonify({'ok': False}), 409
    db.session.add(Vote(session_id=session_id, delegation_id=delegation.id, choice=choice))
    db.session.commit()
    _broadcast_results(session_id)
    return jsonify({'ok': True})

@vote_bp.route('/api/telao/estado')
def api_telao_estado():
    from models.news import News
    session = VoteSession.query.filter_by(status='open').order_by(VoteSession.created_at.desc()).first()
    news = News.query.filter_by(published=True).order_by(News.created_at.desc()).limit(6).all()
    
    # Ajuste para contar apenas delegações distintas e evitar duplicidade
    presentes = Delegation.query.filter_by(status='presente').distinct(Delegation.id).count()
    votantes  = Delegation.query.filter_by(status='votante').distinct(Delegation.id).count()
    
    return jsonify({
        'session': session.to_dict() if session else None,
        'ticker':  [n.title for n in news],
        'quorum': {'presentes': presentes, 'votantes': votantes}
    })

# ══════════════════════════════════════════════════════════════
#  WEBSOCKETS
# ══════════════════════════════════════════════════════════════
@socketio.on('join_session')
def on_join_session(data):
    session = VoteSession.query.get(data.get('session_id'))
    if session: emit('vote_update', session.to_dict())

@socketio.on('join_telao')
def on_join_telao(data):
    join_room('telao')
    session = VoteSession.query.filter_by(status='open').order_by(VoteSession.created_at.desc()).first()
    if session: emit('vote_opened', session.to_dict())

# ══════════════════════════════════════════════════════════════
#  PÁGINA DE VOTAÇÃO DO DELEGADO
# ══════════════════════════════════════════════════════════════

@vote_bp.route('/delegado/votar')
@login_required
def delegate_vote_page():
    # Verifica se o usuário tem permissão de delegado
    if current_user.role != 'delegate': 
        return redirect(url_for('auth.delegate_login'))
    
    # Busca a delegação vinculada ao usuário logado
    delegation = Delegation.query.filter_by(user_id=current_user.id).first()
    
    # Busca apenas votações que estão com status 'open'
    open_sessions = VoteSession.query.filter_by(status='open').all()
    
    # Cria um conjunto (set) de IDs de sessões que o delegado já votou 
    # para desabilitar o botão na interface (bloqueia voto duplo)
    voted_ids = set()
    if delegation:
        voted_ids = {v.session_id for v in Vote.query.filter_by(delegation_id=delegation.id).all()}
    
    return render_template('delegate/vote_page.html', 
                           delegation=delegation, 
                           open_sessions=open_sessions, 
                           voted_ids=voted_ids)