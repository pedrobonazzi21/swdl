# =============================================================
#  SWDL — routes/admin.py
# =============================================================
from flask import (Blueprint, render_template, redirect, url_for,
                   flash, request, abort)
from flask_login import login_required, current_user
from extensions import db
from models.news        import News
from models.agenda      import AgendaItem
from models.inscription import Inscription
from models.delegation  import Delegation
from models.user        import User
from datetime import datetime
from extensions import socketio

admin_bp = Blueprint('admin', __name__)


def admin_required(f):
    """Decorator: só admins e diretores."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            abort(403)
        return f(*args, **kwargs)
    return decorated


@admin_bp.route('/delegacoes/<int:id>/presenca/<status>', methods=['POST'])
@login_required
@admin_required
def set_presence(id, status):
    # status esperados: 'ausente', 'presente', 'votante'
    deleg = Delegation.query.get_or_404(id)
    
    deleg.presence_status = status
    db.session.commit()
    
    # EMISSÃO VIA SOCKET: Avisa o telão em tempo real
    socketio.emit('presenca_update', {
        'id': deleg.id,
        'status': status,
        'country': deleg.country
    })
    
    return {'status': 'success', 'new_status': status}


# ── DASHBOARD HOME ─────────────────────────────────────────────
@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    stats = {
        'news':         News.query.count(),
        'inscriptions': Inscription.query.filter_by(status='pending').count(),
        'delegations':  Delegation.query.count(),
        'agenda':       AgendaItem.query.count(),
    }
    recent_news         = News.query.order_by(News.created_at.desc()).limit(5).all()
    pending_inscriptions = Inscription.query.filter_by(status='pending').order_by(
                           Inscription.submitted_at.desc()).limit(5).all()
    current_agenda      = AgendaItem.query.filter_by(status='now').first()

    return render_template('admin/dashboard.html',
                           stats=stats,
                           recent_news=recent_news,
                           pending_inscriptions=pending_inscriptions,
                           current_agenda=current_agenda)


# ══════════════════════════════════════════════════════════════
#  NOTÍCIAS
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/noticias')
@login_required
@admin_required
def news_list():
    news = News.query.order_by(News.created_at.desc()).all()
    return render_template('admin/news_list.html', news=news)


@admin_bp.route('/noticias/nova', methods=['GET', 'POST'])
@login_required
@admin_required
def news_create():
    if request.method == 'POST':
        news = News(
            title      = request.form['title'],
            body       = request.form['body'],
            category   = request.form.get('category', 'oficial'),
            committee  = request.form.get('committee', 'geral'),
            is_crisis  = bool(request.form.get('is_crisis')),
            published  = bool(request.form.get('published')),
            author_id  = current_user.id,
        )
        db.session.add(news)
        db.session.commit()
        flash('Notícia publicada com sucesso!', 'success')
        return redirect(url_for('admin.news_list'))
    return render_template('admin/news_form.html', news=None)


@admin_bp.route('/noticias/<int:id>/editar', methods=['GET', 'POST'])
@login_required
@admin_required
def news_edit(id):
    news = News.query.get_or_404(id)
    if request.method == 'POST':
        news.title     = request.form['title']
        news.body      = request.form['body']
        news.category  = request.form.get('category', 'oficial')
        news.committee = request.form.get('committee', 'geral')
        news.is_crisis = bool(request.form.get('is_crisis'))
        news.published = bool(request.form.get('published'))
        db.session.commit()
        flash('Notícia atualizada.', 'success')
        return redirect(url_for('admin.news_list'))
    return render_template('admin/news_form.html', news=news)


@admin_bp.route('/noticias/<int:id>/deletar', methods=['POST'])
@login_required
@admin_required
def news_delete(id):
    news = News.query.get_or_404(id)
    db.session.delete(news)
    db.session.commit()
    flash('Notícia removida.', 'info')
    return redirect(url_for('admin.news_list'))


# ══════════════════════════════════════════════════════════════
#  AGENDA
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/agenda')
@login_required
@admin_required
def agenda_list():
    days = {}
    for day in [1, 2, 3]:
        days[day] = AgendaItem.query.filter_by(day=day).order_by(
                    AgendaItem.order, AgendaItem.start_time).all()
    return render_template('admin/agenda_list.html', days=days)


@admin_bp.route('/agenda/novo', methods=['GET', 'POST'])
@login_required
@admin_required
def agenda_create():
    if request.method == 'POST':
        item = AgendaItem(
            event_date  = request.form.get('event_date', ''),
            day         = 1,
            start_time  = request.form['start_time'],
            end_time    = request.form.get('end_time', ''),
            title       = request.form['title'],
            description = request.form.get('description', ''),
            location    = request.form.get('location', ''),
            status      = request.form.get('status', 'auto'),
            committee   = request.form.get('committee', ''),
            order       = int(request.form.get('order', 0)),
        )
        db.session.add(item)
        db.session.commit()
        flash('Atividade adicionada!', 'success')
        return redirect(url_for('admin.agenda_list'))
    return render_template('admin/agenda_form.html', item=None)


@admin_bp.route('/agenda/<int:id>/editar', methods=['GET', 'POST'])
@login_required
@admin_required
def agenda_edit(id):
    item = AgendaItem.query.get_or_404(id)
    if request.method == 'POST':
        item.event_date  = request.form.get('event_date', '')
        item.start_time  = request.form['start_time']
        item.end_time    = request.form.get('end_time', '')
        item.title       = request.form['title']
        item.description = request.form.get('description', '')
        item.location    = request.form.get('location', '')
        item.status      = request.form.get('status', 'auto')
        item.committee   = request.form.get('committee', '')
        item.order       = int(request.form.get('order', 0))
        db.session.commit()
        flash('Atividade updated!', 'success')
        return redirect(url_for('admin.agenda_list'))
    return render_template('admin/agenda_form.html', item=item)


@admin_bp.route('/agenda/<int:id>/deletar', methods=['POST'])
@login_required
@admin_required
def agenda_delete(id):
    item = AgendaItem.query.get_or_404(id)
    db.session.delete(item)
    db.session.commit()
    flash('Item removido.', 'info')
    return redirect(url_for('admin.agenda_list'))


@admin_bp.route('/agenda/<int:id>/status/<string:status>', methods=['POST'])
@login_required
@admin_required
def agenda_set_status(id, status):
    """Muda status de um item rapidamente (ex: marcar como 'now')."""
    allowed = ('now', 'next', 'done', 'break', 'vote', 'crisis', 'open')
    if status not in allowed:
        abort(400)
    if status == 'now':
        AgendaItem.query.filter_by(status='now').update({'status': 'done'})
    item = AgendaItem.query.get_or_404(id)
    item.status = status
    db.session.commit()
    flash(f'Status updated para "{status}".', 'success')
    return redirect(url_for('admin.agenda_list'))


# ══════════════════════════════════════════════════════════════
#  INSCRIÇÕES
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/inscricoes')
@login_required
@admin_required
def inscriptions_list():
    status_filter = request.args.get('status', 'all')
    q = Inscription.query
    if status_filter != 'all':
        q = q.filter_by(status=status_filter)
    inscriptions = q.order_by(Inscription.submitted_at.desc()).all()
    return render_template('admin/inscriptions_list.html',
                           inscriptions=inscriptions,
                           status_filter=status_filter)


@admin_bp.route('/inscricoes/<int:id>')
@login_required
@admin_required
def inscription_detail(id):
    ins = Inscription.query.get_or_404(id)
    return render_template('admin/inscription_detail.html', ins=ins)


@admin_bp.route('/inscricoes/<int:id>/aprovar', methods=['POST'])
@login_required
@admin_required
def inscription_approve(id):
    ins = Inscription.query.get_or_404(id)
    ins.status      = 'approved'
    ins.reviewed_at = datetime.utcnow()
    ins.reviewed_by = current_user.id

    if not ins.delegation:
        deleg = Delegation(inscription_id=ins.id)
        db.session.add(deleg)

    db.session.commit()
    flash(f'Inscrição de {ins.name} aprovada!', 'success')
    return redirect(url_for('admin.inscriptions_list'))


@admin_bp.route('/inscricoes/<int:id>/rejeitar', methods=['POST'])
@login_required
@admin_required
def inscription_reject(id):
    ins = Inscription.query.get_or_404(id)
    ins.status      = 'rejected'
    ins.reviewed_at = datetime.utcnow()
    ins.reviewed_by = current_user.id
    db.session.commit()
    flash(f'Inscrição de {ins.name} rejeitada.', 'info')
    return redirect(url_for('admin.inscriptions_list'))


# ══════════════════════════════════════════════════════════════
#  DELEGAÇÕES (designar países)
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/delegacoes')
@login_required
@admin_required
def delegations_list():
    delegations = Delegation.query.all()
    return render_template('admin/delegations_list.html',
                           delegations=delegations)


@admin_bp.route('/delegacoes/<int:id>/designar', methods=['GET', 'POST'])
@login_required
@admin_required
def delegation_assign(id):
    deleg = Delegation.query.get_or_404(id)
    if request.method == 'POST':
        deleg.country      = request.form['country']
        deleg.country_flag = request.form.get('flag', '')
        deleg.committee    = request.form['committee']
        deleg.pair_name    = request.form.get('pair_name', '')
        db.session.commit()
        flash(f'País {deleg.country} designado com sucesso!', 'success')
        return redirect(url_for('admin.delegations_list'))
    return render_template('admin/delegation_assign.html', deleg=deleg)


# ══════════════════════════════════════════════════════════════
#  CRISE BANNER
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/crise/ativar', methods=['POST'])
@login_required
@admin_required
def crisis_activate():
    message = request.form.get('message', 'Crise diplomática ativada.')
    flash(f'Banner de crise ativado: "{message}"', 'warning')
    return redirect(url_for('admin.dashboard'))


@admin_bp.route('/crise/desativar', methods=['POST'])
@login_required
@admin_required
def crisis_deactivate():
    flash('Banner de crise desativado.', 'info')
    return redirect(url_for('admin.dashboard'))


# ══════════════════════════════════════════════════════════════
#  CRIAR CREDENCIAIS DO DELEGADO
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/delegacoes/<int:id>/credenciais', methods=['POST'])
@login_required
@admin_required
def delegation_create_credentials(id):
    """Cria login para o delegado acessar o portal."""
    from models.user import User
    deleg = Delegation.query.get_or_404(id)

    if not deleg.inscription:
        flash('Delegação sem inscrição vinculada.', 'error')
        return redirect(url_for('admin.delegations_list'))

    ins = deleg.inscription

    existing = User.query.filter_by(email=ins.email, role='delegate').first()
    if existing:
        flash(f'Delegado {ins.name} já possui credenciais.', 'info')
        return redirect(url_for('admin.delegations_list'))

    import re
    first_name = re.sub(r'[^a-zA-Z]', '', ins.name.split()[0]).lower()[:4]
    password   = f'{first_name}2026'

    user = User(name=ins.name, email=ins.email, role='delegate')
    user.set_password(password)
    db.session.add(user)
    db.session.flush()

    deleg.user_id = user.id
    db.session.commit()

    flash(
        f'Credenciais criadas para {ins.name} → '
        f'Login: {ins.email} | Senha: {password}',
        'success'
    )
    return redirect(url_for('admin.delegations_list'))


# ══════════════════════════════════════════════════════════════
#  SEED DE TESTE (remover em produção)
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/seed-teste')
@login_required
@admin_required
def seed_test_delegate():
    """Cria um delegado de teste completo. Remover antes do evento."""
    from models.user        import User
    from models.inscription import Inscription
    from models.delegation  import Delegation
    from datetime import datetime

    if User.query.filter_by(email='delegado@teste.com').first():
        flash('Delegado de teste já existe! Login: delegado@teste.com / teste2026', 'info')
        return redirect(url_for('admin.delegations_list'))

    ins = Inscription(
        name         = 'Ana Silva (Teste)',
        email        = 'delegado@teste.com',
        phone        = '(19) 99999-0000',
        grade        = '2º Ano EM',
        partner_name = 'Bruno Costa (Teste)',
        motivation   = 'Quero representar o Brasil no CS!',
        interests    = 'Paz e Segurança, Direitos Humanos',
        type         = 'delegate',
        status       = 'approved',
        reviewed_at  = datetime.utcnow(),
    )
    db.session.add(ins)
    db.session.flush()

    user = User(name='Ana Silva (Teste)', email='delegado@teste.com', role='delegate')
    user.set_password('teste2026')
    db.session.add(user)
    db.session.flush()

    deleg = Delegation(
        inscription_id = ins.id,
        user_id        = user.id,
        country        = 'Brasil',
        country_flag   = '🇧🇷',
        committee      = 'cs',
        pair_name      = 'Bruno Costa (Teste)',
        accepted       = False,
        dpo_uploaded   = False,
    )
    db.session.add(deleg)
    db.session.commit()

    flash('✅ Delegado de teste criado! Login: delegado@teste.com / teste2026', 'success')
    return redirect(url_for('admin.delegations_list'))


# ══════════════════════════════════════════════════════════════
#  CRIAR DELEGADO MANUALMENTE
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/delegados/novo', methods=['GET', 'POST'])
@login_required
@admin_required
def delegate_create():
    """Admin cria um delegado diretamente, sem precisar de inscrição."""
    from models.user        import User
    from models.inscription import Inscription
    from models.delegation  import Delegation
    from datetime import datetime
    import re

    error = None

    if request.method == 'POST':
        name       = request.form['name'].strip()
        email      = request.form['email'].strip()
        partner    = request.form.get('partner_name', '').strip()
        country    = request.form.get('country', '').strip()
        flag       = request.form.get('flag', '').strip()
        flag_url   = request.form.get('flag_url', '').strip()
        committee  = request.form.get('committee', '').strip()

        if User.query.filter_by(email=email).first():
            error = f'Já existe um usuário com o e-mail {email}.'
        else:
            first = re.sub(r'[^a-zA-Z]', '', name.split()[0]).lower()[:4]
            password = f'{first}2026'

            ins = Inscription(
                name         = name,
                email        = email,
                partner_name = partner,
                type         = 'delegate',
                status       = 'approved',
                reviewed_at  = datetime.utcnow(),
                reviewed_by  = current_user.id,
            )
            db.session.add(ins)

            user = User(name=name, email=email, role='delegate')
            user.set_password(password)
            db.session.add(user)
            db.session.flush()

            deleg = Delegation(
                inscription_id = ins.id,
                user_id        = user.id,
                country        = country,
                country_flag   = flag,
                flag_url       = flag_url,
                committee      = committee,
                pair_name      = partner,
            )
            db.session.add(deleg)
            db.session.commit()

            flash(
                f'✅ Delegado criado! '
                f'Login: {email} | Senha: {password}',
                'success'
            )
            return redirect(url_for('admin.delegate_create'))

    return render_template('admin/delegate_create.html', error=error)


# ══════════════════════════════════════════════════════════════
#  NOVO: CONTROLE DE TELA DA CHAMADA PÚBLICA
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/chamada', methods=['GET'])
@login_required
@admin_required
def chamada_panel():
    """Painel onde o admin faz a chamada."""
    committee_filter = request.args.get('committee', 'all')
    q = Delegation.query.filter(Delegation.country != None)
    
    if committee_filter != 'all':
        q = q.filter_by(committee=committee_filter)
        
    delegations = q.order_by(Delegation.country).all()
    return render_template('admin/chamada.html', 
                           delegations=delegations, 
                           committee_filter=committee_filter)


@admin_bp.route('/chamada/controlar-tela', methods=['POST'])
@login_required
@admin_required
def chamada_control_screen():
    """Força o telão a renderizar a grade da chamada ou voltar para o idle com diagnóstico de erro."""
    from flask import jsonify
    try:
        data = request.get_json() or {}
        action = data.get('action')  # 'show' ou 'hide'
        
        if action == 'show':
            # Busca o status completo de presença atual de todas as delegações
            delegations = Delegation.query.filter(Delegation.country != None).order_by(Delegation.country).all()
            
            lista_paises = []
            for d in delegations:
                lista_paises.append({
                    'id': d.id,
                    'country': d.country,
                    'flag': getattr(d, 'country_flag', ''),
                    'flag_url': getattr(d, 'flag_url', ''),
                    'status': getattr(d, 'presence_status', 'ausente') or 'ausente',
                    'committee': d.committee
                })
            
            socketio.emit('chamada_screen', {'action': 'show', 'countries': lista_paises})
        else:
            socketio.emit('chamada_screen', {'action': 'hide'})
            
        return jsonify({'status': 'success'})

    except Exception as e:
        # Se o Python quebrar, ele vai capturar o motivo real e devolver como JSON estruturado!
        return jsonify({'status': 'error', 'python_error': str(e)}), 500
