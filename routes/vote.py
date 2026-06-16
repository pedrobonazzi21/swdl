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

vote_bp = Blueprint('vote', __name__)

def _broadcast_results(session_id):
    """Emite os resultados atualizados para todos os clientes."""
    session = VoteSession.query.get(session_id)
    if session:
        data = session.to_dict()
        socketio.emit('vote_update', data, room=f'session_{session_id}')
        socketio.emit('vote_update', data, room='admin')
        socketio.emit('vote_update', data, room='telao')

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
    
    voted_ids = []
    if delegation:
        voted_ids = [v.session_id for v in Vote.query.filter_by(delegation_id=delegation.id).all()]
    
    return render_template('delegate/vote_page.html', 
                           delegation=delegation, 
                           open_sessions=open_sessions, 
                           voted_ids=voted_ids)

@vote_bp.route('/admin/votacoes')
@login_required
def vote_list():
    if not current_user.is_admin(): return redirect(url_for('auth.login'))
    sessions = VoteSession.query.order_by(VoteSession.created_at.desc()).all()
    return render_template('admin/vote_list.html', sessions=sessions)

@vote_bp.route('/admin/votacoes/nova', methods=['GET', 'POST'])
@login_required
def vote_create():
    if not current_user.is_admin(): return redirect(url_for('auth.login'))
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description', '')
        duration_sec = int(request.form.get('duration_sec', 120))
        committee = request.form.get('committee', 'geral')

        session = VoteSession(
            title=title, 
            description=description,
            duration_sec=duration_sec,
            committee=committee,
            status='open', 
            created_by=current_user.id
        )
        db.session.add(session)
        db.session.commit()
        
        # Alerta síncrono via WebSocket para todos os delegados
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

@vote_bp.route('/admin/votacoes/resultados/<int:id>')
@login_required
def vote_results(id):
    if not current_user.is_admin(): return redirect(url_for('auth.login'))
    session = VoteSession.query.get_or_404(id)
    return render_template('admin/vote_results.html', session=session)

@vote_bp.route('/api/votar', methods=['POST'])
@login_required
def api_submit_vote():
    if current_user.role != 'delegate': 
        return jsonify({'ok': False, 'message': 'Não autorizado'}), 403
    
    data = request.get_json() or {}
    session_id = data.get('session_id')
    choice = data.get('choice')

    if not session_id or not choice:
        return jsonify({'ok': False, 'message': 'Dados incompletos'}), 400

    delegation = Delegation.query.filter_by(user_id=current_user.id).first()
    if not delegation:
        return jsonify({'ok': False, 'message': 'Delegação não encontrada'}), 404
    
    if Vote.query.filter_by(session_id=session_id, delegation_id=delegation.id).first():
        return jsonify({'ok': False, 'message': 'Já votou nesta sessão'}), 409
        
    novo_voto = Vote(session_id=session_id, delegation_id=delegation.id, choice=choice)
    db.session.add(novo_voto)
    db.session.commit()
    
    _broadcast_results(session_id)
    return jsonify({'ok': True})

@socketio.on('join_delegates')
def on_join_delegates(data):
    join_room('all_delegates')
    open_sessions = VoteSession.query.filter_by(status='open').all()
    if open_sessions:
        emit('open_sessions', [s.to_dict() for s in open_sessions])