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
#  TELÃO E PÁGINAS DO DELEGADO
# ══════════════════════════════════════════════════════════════

@vote_bp.route('/telao')
def telao():
    return render_template('telao.html')

@vote_bp.route('/delegado/votar')
@login_required
def delegate_vote_page():
    if current_user.role != 'delegate': 
        return redirect(url_for('auth.delegate_login'))
    
    delegation = Delegation.query.filter_by(user_id=current_user.id).first()
    open_sessions = VoteSession.query.filter_by(status='open').all()
    
    voted_ids = set()
    if delegation:
        voted_ids = {v.session_id for v in Vote.query.filter_by(delegation_id=delegation.id).all()}
    
    return render_template('delegate/vote_page.html', 
                           delegation=delegation, 
                           open_sessions=open_sessions, 
                           voted_ids=voted_ids)

# ══════════════════════════════════════════════════════════════
#  ADMIN E API
# ══════════════════════════════════════════════════════════════

@vote_bp.route('/admin/votacoes')
@login_required
def vote_list():
    if not current_user.is_admin(): return redirect(url_for('auth.login'))
    sessions = VoteSession.query.order_by(VoteSession.created_at.desc()).all()
    return render_template('admin/vote_list.html', sessions=sessions)

@vote_bp.route('/admin/votacoes/resultados/<int:id>')
@login_required
def vote_results(id):
    """Exibe os resultados detalhados de uma votação."""
    if not current_user.is_admin(): return redirect(url_for('auth.login'))
    session = VoteSession.query.get_or_404(id)
    return render_template('admin/vote_results.html', session=session)

@vote_bp.route('/admin/votacoes/nova', methods=['GET', 'POST'])
@login_required
def vote_create():
    if not current_user.is_admin(): return redirect(url_for('auth.login'))
    if request.method == 'POST':
        session = VoteSession(title=request.form['title'], status='open', created_by=current_user.id)
        db.session.add(session); db.session.commit()
        
        # ATUALIZAÇÃO: Emitindo alerta de nova votação para todos os delegados[cite: 8]
        socketio.emit('vote_opened', session.to_dict(), room='all_delegates')
        
        return redirect(url_for('vote.vote_list'))
    return render_template('admin/vote_form.html')

@vote_bp.route('/admin/votacoes/fechar/<int:id>', methods=['POST'])
@login_required
def vote_close(id):
    if not current_user.is_admin(): return redirect(url_for('auth.login'))
    session = VoteSession.query.get_or_404(id)
    session.status = 'closed'
    session.closed_at = datetime.utcnow()
    db.session.commit()
    socketio.emit('vote_closed', session.to_dict(), room='admin')
    socketio.emit('vote_closed', {'id': id}, room='all_delegates')
    return redirect(url_for('vote.vote_list'))

@vote_bp.route('/admin/votacoes/deletar/<int:id>', methods=['POST'])
@login_required
def vote_delete(id):
    if not current_user.is_admin(): return redirect(url_for('auth.login'))
    session = VoteSession.query.get_or_404(id)
    db.session.delete(session)
    db.session.commit()
    flash('Votação deletada.', 'success')
    return redirect(url_for('vote.vote_list'))

# ══════════════════════════════════════════════════════════════
#  WEBSOCKETS
# ══════════════════════════════════════════════════════════════
@socketio.on('join_telao')
def on_join_telao(data):
    join_room('telao')

@socketio.on('join_delegates')
def on_join_delegates(data):
    join_room('all_delegates')
    # ATUALIZAÇÃO: Envia sessões abertas automaticamente ao conectar[cite: 8]
    open_sessions = VoteSession.query.filter_by(status='open').all()
    if open_sessions:
        emit('open_sessions', [s.to_dict() for s in open_sessions])