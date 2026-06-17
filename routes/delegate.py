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
from models.document    import Document
from models.theme       import Theme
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

    if delegation and delegation.theme_id:
        documentos = Document.query.filter(
            db.or_(Document.theme_id == delegation.theme_id, Document.theme_id.is_(None))
        ).order_by(Document.created_at.desc()).all()
    else:
        documentos = Document.query.filter(Document.theme_id.is_(None))\
            .order_by(Document.created_at.desc()).all()

    return render_template('delegate/dashboard.html',
                           delegation=delegation,
                           recent_news=recent_news,
                           current_item=current_item,
                           next_item=next_item,
                           documentos=documentos)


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

        # Valida extensão
        allowed = {'pdf', 'doc', 'docx'}
        ext = file.filename.rsplit('.', 1)[-1].lower()
        if ext not in allowed:
            flash('Formato inválido. Envie PDF, DOC ou DOCX.', 'error')
            return redirect(url_for('delegate.dpo_upload'))

        # Salva o arquivo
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


# ── DOWNLOAD DE DOCUMENTOS ─────────────────────────────────────
@delegate_bp.route('/delegado/documentos/<int:id>/download')
@login_required
@delegate_required
def documento_download(id):
    """Download de documento enviado pelo admin."""
    from flask import send_file
    doc = Document.query.get_or_404(id)
    if not os.path.isfile(doc.file_path):
        flash('Arquivo não encontrado.', 'error')
        return redirect(url_for('delegate.dashboard'))
    return send_file(
        doc.file_path,
        as_attachment=True,
        download_name=doc.filename(),
    )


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