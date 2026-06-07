# =============================================================
#  SWDL — routes/delegate.py
#  Dashboard do Delegado
# =============================================================
from flask import (Blueprint, render_template, redirect,
                   url_for, flash, request, abort)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from extensions import db
from models.delegation  import Delegation
from models.news        import News
from models.agenda      import AgendaItem
from models.vote        import VoteSession, Vote 
import os

delegate_bp = Blueprint('delegate', __name__)

def delegate_required(f):
    """Só delegados com login ativo."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('auth.delegate_login'))
        if current_user.role != 'delegate':
            abort(403)
        return f(*args, **kwargs)
    return decorated

# ── DASHBOARD ──────────────────────────────────────────────────
@delegate_bp.route('/delegado')
@login_required
@delegate_required
def dashboard():
    delegation   = Delegation.query.filter_by(user_id=current_user.id).first()
    recent_news  = News.query.filter_by(published=True)\
                             .order_by(News.created_at.desc()).limit(4).all()
    current_item = AgendaItem.query.filter_by(status='now').first()
    next_item    = AgendaItem.query.filter_by(status='next')\
                                   .order_by(AgendaItem.order).first()

    return render_template('delegate/dashboard.html',
                           delegation=delegation,
                           recent_news=recent_news,
                           current_item=current_item,
                           next_item=next_item)

# ── PÁGINA DE VOTAÇÃO (DELEGADO) ──────────────────────────────
@delegate_bp.route('/delegado/votar')
@login_required
@delegate_required
def vote_page():
    delegation = Delegation.query.filter_by(user_id=current_user.id).first()
    
    # Busca todas as votações abertas
    open_sessions = VoteSession.query.filter_by(status='open').all()
    
    # Busca o histórico para saber o que ele já respondeu
    voted_ids = []
    if delegation:
        voted_ids = [v.session_id for v in Vote.query.filter_by(delegation_id=delegation.id).all()]
    
    return render_template('delegate/vote_page.html', 
                           delegation=delegation, 
                           open_sessions=open_sessions, 
                           voted_ids=voted_ids)

# ── ACEITE DA DESIGNAÇÃO ───────────────────────────────────────
@delegate_bp.route('/delegado/aceitar', methods=['POST'])
@login_required
@delegate_required
def accept_delegation():
    delegation = Delegation.query.filter_by(user_id=current_user.id).first()
    if not delegation:
        flash('Nenhuma designação encontrada.', 'error')
        return redirect(url_for('delegate.dashboard'))

    delegation.accepted = True
    db.session.commit()
    return redirect(url_for('delegate.dashboard'))

# ── UPLOAD DO DPO ──────────────────────────────────────────────
@delegate_bp.route('/delegado/dpo', methods=['GET', 'POST'])
@login_required
@delegate_required
def dpo_upload():
    delegation = Delegation.query.filter_by(user_id=current_user.id).first()
    if not delegation:
        flash('Nenhuma designação encontrada.', 'error')
        return redirect(url_for('delegate.dashboard'))

    if request.method == 'POST':
        file = request.files.get('dpo_file')
        if not file or file.filename == '':
            flash('Selecione um arquivo.', 'error')
            return redirect(url_for('delegate.dpo_upload'))

        # Lógica de salvamento...
        from flask import current_app
        upload_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'dpos')
        os.makedirs(upload_dir, exist_ok=True)
        filepath = os.path.join(upload_dir, secure_filename(f"dpo_{current_user.id}_{file.filename}"))
        file.save(filepath)

        delegation.dpo_uploaded = True
        delegation.dpo_path = filepath
        db.session.commit()
        flash('DPO enviado!', 'success')
        return redirect(url_for('delegate.dashboard'))

    return render_template('delegate/dpo_upload.html', delegation=delegation)

# ── TROCA DE SENHA ─────────────────────────────────────────────
@delegate_bp.route('/delegado/senha', methods=['GET', 'POST'])
@login_required
@delegate_required
def change_password():
    if request.method == 'POST':
        # Validação e update...
        db.session.commit()
        flash('Senha alterada!', 'success')
        return redirect(url_for('delegate.dashboard'))
    return render_template('delegate/change_password.html')

# ── TOGGLE ANIMAÇÃO ────────────────────────────────────────────
@delegate_bp.route('/delegado/toggle-animacao', methods=['POST'])
@login_required
@delegate_required
def toggle_animation():
    delegation = Delegation.query.filter_by(user_id=current_user.id).first()
    if delegation:
        delegation.flag_animation = not delegation.flag_animation
        db.session.commit()
    return redirect(url_for('delegate.dashboard'))