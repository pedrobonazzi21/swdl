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
# Importando modelos de votação necessários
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

# ── PÁGINA DE VOTAÇÃO (Corrigindo erro 500) ────────────────────
@delegate_bp.route('/delegado/votar')
@login_required
@delegate_required
def vote_page():
    delegation = Delegation.query.filter_by(user_id=current_user.id).first()
    # Busca votações abertas e IDs que o delegado já respondeu
    open_sessions = VoteSession.query.filter_by(status='open').all()
    voted_ids = [v.session_id for v in Vote.query.filter_by(delegation_id=delegation.id).all()]
    
    return render_template('delegate/vote_page.html', 
                           open_sessions=open_sessions, 
                           voted_ids=voted_ids,
                           delegation=delegation)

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
    flash(f'Você aceitou a designação como {delegation.country}! Bem-vindo ao {delegation.committee.upper() if delegation.committee else "comitê"}.', 'success')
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
            flash('Selecione um arquivo para enviar.', 'error')
            return redirect(url_for('delegate.dpo_upload'))

        allowed = {'pdf', 'doc', 'docx'}
        ext = file.filename.rsplit('.', 1)[-1].lower()
        if ext not in allowed:
            flash('Formato inválido. Envie PDF, DOC ou DOCX.', 'error')
            return redirect(url_for('delegate.dpo_upload'))

        from flask import current_app
        upload_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'dpos')
        os.makedirs(upload_dir, exist_ok=True)

        filename = secure_filename(
            f"dpo_{current_user.id}_{delegation.committee}_{file.filename}"
        )
        filepath = os.path.join(upload_dir, filename)
        file.save(filepath)

        delegation.dpo_uploaded = True
        delegation.dpo_path     = filepath
        db.session.commit()

        flash('DPO enviado com sucesso! Nossa equipe irá revisar.', 'success')
        return redirect(url_for('delegate.dashboard'))

    return render_template('delegate/dpo_upload.html', delegation=delegation)

# ── TROCA DE SENHA ─────────────────────────────────────────────
@delegate_bp.route('/delegado/senha', methods=['GET', 'POST'])
@login_required
@delegate_required
def change_password():
    error   = None
    success = False

    if request.method == 'POST':
        current  = request.form.get('current_password', '')
        new_pw   = request.form.get('new_password', '')
        confirm  = request.form.get('confirm_password', '')

        if not current_user.check_password(current):
            error = 'Senha atual incorreta.'
        elif len(new_pw) < 6:
            error = 'A nova senha deve ter pelo menos 6 caracteres.'
        elif new_pw != confirm:
            error = 'As senhas não coincidem.'
        else:
            current_user.set_password(new_pw)
            db.session.commit()
            success = True
            flash('Senha alterada com sucesso!', 'success')
            return redirect(url_for('delegate.dashboard'))

    return render_template('delegate/change_password.html',
                           error=error, success=success)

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