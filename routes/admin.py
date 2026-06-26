# =============================================================
#  SWDL — routes/admin.py
# =============================================================
from flask import (Blueprint, render_template, redirect, url_for,
                   flash, request, abort, jsonify, send_file)
from flask_login import login_required, current_user
from extensions import db, socketio
from models.news         import News
from models.agenda       import AgendaItem
from models.inscription  import Inscription
from models.delegation   import Delegation
from models.user         import User
from models.student      import Student
from models.document     import Document
from models.event_config import EventConfig
from datetime import datetime
import os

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


@admin_bp.context_processor
def inject_globals():
    from models.theme import Theme
    try:
        themes = Theme.query.order_by(Theme.name).all()
        phase  = EventConfig.get_phase()
        return dict(available_themes=themes, event_phase=phase)
    except Exception:
        db.session.rollback()
        return dict(available_themes=[], event_phase='pre')


# ── DASHBOARD HOME ─────────────────────────────────────────────
@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    stats = {
        'news':          News.query.count(),
        'inscriptions':  Inscription.query.filter_by(status='pending').count(),
        'students':      Student.query.count(),
        'delegations':   Delegation.query.count(),
        'agenda':        AgendaItem.query.count(),
        'participations': 0,
        'certificates': Student.query.filter(Student.certificate_released == True).count(),
    }
    recent_students      = Student.query.order_by(Student.created_at.desc()).limit(5).all()
    recent_news          = News.query.order_by(News.created_at.desc()).limit(5).all()
    pending_inscriptions = Inscription.query.filter_by(status='pending').order_by(
                           Inscription.submitted_at.desc()).limit(5).all()
    current_agenda       = AgendaItem.query.filter_by(status='now').first()
    event_phase          = EventConfig.get_phase()

    return render_template('admin/dashboard.html',
                           stats=stats,
                           recent_news=recent_news,
                           recent_students=recent_students,
                           pending_inscriptions=pending_inscriptions,
                           current_agenda=current_agenda,
                           event_phase=event_phase)


# ══════════════════════════════════════════════════════════════
#  TEMAS / DEBATES (Substitui os antigos Comitês)
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/temas')
@login_required
@admin_required
def themes_list():
    from models.theme import Theme
    themes = Theme.query.order_by(Theme.name).all()
    return render_template('admin/themes_list.html', themes=themes)


@admin_bp.route('/temas/novo', methods=['POST'])
@login_required
@admin_required
def theme_create():
    from models.theme import Theme
    name = request.form.get('name', '').strip()
    if not name:
        flash('O nome do tema não pode estar vazio.', 'error')
        return redirect(url_for('admin.themes_list'))
        
    if Theme.query.filter_by(name=name).first():
        flash('Já existe um tema com este nome.', 'error')
        return redirect(url_for('admin.themes_list'))
        
    theme = Theme(name=name)
    db.session.add(theme)
    db.session.commit()
    flash(f'Tema "{name}" criado com sucesso!', 'success')
    return redirect(url_for('admin.themes_list'))


@admin_bp.route('/temas/<int:id>/deletar', methods=['POST'])
@login_required
@admin_required
def theme_delete(id):
    from models.theme import Theme
    theme = Theme.query.get_or_404(id)
    db.session.delete(theme)
    db.session.commit()
    flash('Tema deletado.', 'info')
    return redirect(url_for('admin.themes_list'))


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
            day         = int(request.form['day']),
            start_time  = request.form['start_time'],
            end_time    = request.form.get('end_time', ''),
            title       = request.form['title'],
            description = request.form.get('description', ''),
            location    = request.form.get('location', ''),
            status      = request.form.get('status', 'next'),
            committee   = request.form.get('committee', ''),
            order       = int(request.form.get('order', 0)),
        )
        db.session.add(item)
        db.session.commit()
        flash('Item de agenda adicionado!', 'success')
        return redirect(url_for('admin.agenda_list'))
    return render_template('admin/agenda_form.html', item=None)


@admin_bp.route('/agenda/<int:id>/editar', methods=['GET', 'POST'])
@login_required
@admin_required
def agenda_edit(id):
    item = AgendaItem.query.get_or_404(id)
    if request.method == 'POST':
        item.day         = int(request.form['day'])
        item.start_time  = request.form['start_time']
        item.end_time    = request.form.get('end_time', '')
        item.title       = request.form['title']
        item.description = request.form.get('description', '')
        item.location    = request.form.get('location', '')
        item.status      = request.form.get('status', 'next')
        item.committee   = request.form.get('committee', '')
        item.order       = int(request.form.get('order', 0))
        db.session.commit()
        flash('Agenda atualizada.', 'success')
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
    # Se marcando como 'now', remove 'now' dos outros
    if status == 'now':
        AgendaItem.query.filter_by(status='now').update({'status': 'done'})
    item = AgendaItem.query.get_or_404(id)
    item.status = status
    db.session.commit()
    flash(f'Status atualizado para "{status}".', 'success')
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

    # Cria delegação vazia (país será designado depois)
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


@admin_bp.route('/delegacoes/<int:id>/deletar', methods=['POST'])
@login_required
@admin_required
def delegation_delete(id):
    from models.vote import Vote
    deleg = Delegation.query.get_or_404(id)

    # Deleta os votos da delegação primeiro para evitar erros de Foreign Key
    Vote.query.filter_by(delegation_id=deleg.id).delete()

    user_to_delete = None
    if deleg.user_id:
        user_to_delete = User.query.get(deleg.user_id)

    ins_to_delete = None
    if deleg.inscription_id:
        ins_to_delete = Inscription.query.get(deleg.inscription_id)

    db.session.delete(deleg)

    if user_to_delete:
        db.session.delete(user_to_delete)

    if ins_to_delete:
        db.session.delete(ins_to_delete)

    db.session.commit()
    flash('Delegação e login deletados com sucesso.', 'success')
    return redirect(url_for('admin.delegations_list'))


# ══════════════════════════════════════════════════════════════
#  CRISE BANNER
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/crise/ativar', methods=['POST'])
@login_required
@admin_required
def crisis_activate():
    # Em produção: salvar mensagem no DB ou cache e fazer push via WebSocket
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
#  CRONÔMETRO DE ORATÓRIA
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/cronometro')
@login_required
@admin_required
def cronometro_panel():
    """Painel de controle do cronômetro de oratória."""
    return render_template('admin/cronometro.html')


# ── WebSocket direto: admin → telão ────────────────────────
@socketio.on('admin_timer_start')
def on_admin_timer_start(data):
    duration = int((data or {}).get('duration', 90))
    print(f'[CRONOMETRO WS] start duration={duration}')
    socketio.emit('speech_timer_start', {'duration': duration}, room='telao')


@socketio.on('admin_timer_stop')
def on_admin_timer_stop(data):
    print('[CRONOMETRO WS] stop')
    socketio.emit('speech_timer_stop', {}, room='telao')


@socketio.on('admin_timer_reset')
def on_admin_timer_reset(data):
    print('[CRONOMETRO WS] reset')
    socketio.emit('speech_timer_reset', {}, room='telao')


# ══════════════════════════════════════════════════════════════
#  LISTA DE ORADORES
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/oradores')
@login_required
@admin_required
def oradores_panel():
    """Painel para admin selecionar oradores."""
    committee_filter = request.args.get('committee', 'all')

    committees_query = db.session.query(Delegation.committee).filter(
        Delegation.committee.isnot(None),
        Delegation.committee != ''
    ).distinct().all()
    available_committees = sorted([c[0] for c in committees_query])

    q = Delegation.query
    if committee_filter != 'all':
        q = q.filter_by(committee=committee_filter)
    delegations = q.order_by(Delegation.country).all()

    return render_template('admin/oradores.html',
                           delegations=delegations,
                           committee_filter=committee_filter,
                           available_committees=available_committees)


@admin_bp.route('/oradores/toggle', methods=['POST'])
@login_required
@admin_required
def oradores_toggle():
    """AJAX — adiciona/remove delegacao da lista de oradores."""
    data = request.get_json(silent=True) or {}
    deleg_id = data.get('id')
    if not deleg_id:
        return jsonify({'status': 'error', 'message': 'ID obrigatório'}), 400

    deleg = Delegation.query.get(deleg_id)
    if not deleg:
        return jsonify({'status': 'error', 'message': 'Delegação não encontrada'}), 404

    deleg.orador = not deleg.orador
    db.session.commit()

    # Se o telao estiver exibindo a lista, atualiza em tempo real
    orador_payload = {
        'id':        deleg.id,
        'country':   deleg.country or '?',
        'flag':      deleg.country_flag or '',
        'flag_url':  deleg.flag_url or '',
        'committee': deleg.committee or '',
    }
    socketio.emit('oradores_toggle', {
        'orador': deleg.orador,
        'delegacao': orador_payload,
    }, room='telao')

    return jsonify({
        'status': 'success',
        'orador': deleg.orador,
        'id': deleg.id,
        'country': deleg.country,
        'flag': deleg.country_flag or '',
        'flag_url': deleg.flag_url or '',
        'committee': deleg.committee or '',
    })


@admin_bp.route('/oradores/telao', methods=['POST'])
@login_required
@admin_required
def oradores_control_screen():
    """Controla exibição da lista de oradores no telão."""
    data = request.get_json(silent=True) or {}
    action = data.get('action', 'show')
    print(f'[ORADORES] Controle telao: action={action} (por {current_user.email})')

    if action == 'show':
        committee_filter = data.get('committee', 'all')
        q = Delegation.query.filter(Delegation.orador == True)
        if committee_filter != 'all':
            q = q.filter_by(committee=committee_filter)
        oradores = q.order_by(Delegation.country).all()

        payload = {
            'committee': committee_filter,
            'oradores': [{
                'id':        d.id,
                'country':   d.country or '?',
                'flag':      d.country_flag or '',
                'flag_url':  d.flag_url or '',
                'committee': d.committee or '',
            } for d in oradores],
        }
        socketio.emit('oradores_show', payload, room='telao')
    else:
        socketio.emit('oradores_hide', {}, room='telao')

    return jsonify({'status': 'success', 'action': action})


# ══════════════════════════════════════════════════════════════
#  DPOs (Documento de Posição Oficial)
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/dpos')
@login_required
@admin_required
def dpos_list():
    """Lista todos os DPOs enviados pelos delegados."""
    from models.delegation import Delegation
    dpos = Delegation.query.filter(Delegation.dpo_uploaded == True)\
        .order_by(Delegation.id.desc()).all()
    return render_template('admin/dpos_list.html', dpos=dpos)


@admin_bp.route('/dpos/<int:id>/download')
@login_required
@admin_required
def dpo_download(id):
    """Faz o download do arquivo DPO."""
    from flask import send_file
    from models.delegation import Delegation
    import os

    deleg = Delegation.query.get_or_404(id)
    if not deleg.dpo_path or not os.path.isfile(deleg.dpo_path):
        flash('Arquivo DPO não encontrado no servidor.', 'error')
        return redirect(url_for('admin.dpos_list'))

    return send_file(
        deleg.dpo_path,
        as_attachment=True,
        download_name=os.path.basename(deleg.dpo_path)
    )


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

    # Verifica se já tem conta
    existing = User.query.filter_by(email=ins.email, role='delegate').first()
    if existing:
        flash(f'Delegado {ins.name} já possui credenciais.', 'info')
        return redirect(url_for('admin.delegations_list'))

    # Gera senha padrão: primeiros 4 chars do nome + ano
    import re
    first_name = re.sub(r'[^a-zA-Z]', '', ins.name.split()[0]).lower()[:4]
    password   = f'{first_name}2025'

    user = User(name=ins.name, email=ins.email, role='delegate')
    user.set_password(password)
    db.session.add(user)
    db.session.flush()  # garante o user.id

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

    # Evita duplicata
    if User.query.filter_by(email='delegado@teste.com').first():
        flash('Delegado de teste já existe! Login: delegado@teste.com / teste2025', 'info')
        return redirect(url_for('admin.delegations_list'))

    # 1. Inscrição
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

    # 2. Usuário
    user = User(name='Ana Silva (Teste)', email='delegado@teste.com', role='delegate')
    user.set_password('teste2025')
    db.session.add(user)
    db.session.flush()

    # 3. Delegação com país designado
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

    flash('✅ Delegado de teste criado! Login: delegado@teste.com / teste2025', 'success')
    return redirect(url_for('admin.delegations_list'))


# ══════════════════════════════════════════════════════════════
#  CRIAR ALUNO (Step 1: apenas conta)
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/alunos/novo', methods=['GET', 'POST'])
@login_required
@admin_required
def delegate_create():
    """Step 1: cria apenas a conta do aluno (name + email).
    A designação de país/tema/dupla é feita depois em /alunos."""
    from models.user        import User
    from models.inscription import Inscription
    from models.student     import Student
    from datetime import datetime
    import re

    error = None

    if request.method == 'POST':
        name  = request.form['name'].strip()
        email = request.form['email'].strip()

        if User.query.filter_by(email=email).first():
            error = f'Já existe um usuário com o e-mail {email}.'
        else:
            first    = re.sub(r'[^a-zA-Z]', '', name.split()[0]).lower()[:4]
            password = f'{first}2025'

            ins = Inscription(
                name        = name,
                email       = email,
                type        = 'delegate',
                status      = 'approved',
                reviewed_at = datetime.utcnow(),
                reviewed_by = current_user.id,
            )
            db.session.add(ins)

            user = User(name=name, email=email, role='student')
            user.set_password(password)
            db.session.add(user)
            db.session.flush()

            student = Student(
                user_id = user.id,
                name    = name,
                email   = email,
            )
            db.session.add(student)
            db.session.commit()

            flash(
                f'✅ Conta de aluno criada! '
                f'Login: {email} | Senha: {password} | '
                f'ID Global: {student.global_id[:12]}...',
                'success'
            )
            return redirect(url_for('admin.students_list'))

    return render_template('admin/delegate_create.html', error=error)


# ══════════════════════════════════════════════════════════════
#  LISTAR ALUNOS
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/alunos')
@login_required
@admin_required
def students_list():
    """Lista todos os alunos cadastrados com status da designação."""
    students = Student.query.order_by(Student.created_at.desc()).all()
    return render_template('admin/students_list.html', students=students)


# ══════════════════════════════════════════════════════════════
#  CONVOCAR ALUNOS PARA SIMULAÇÃO
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/convocar')
@login_required
@admin_required
def convocar_page():
    """Lista alunos prontos para serem convocados à simulação."""
    from models.theme import Theme
    students = Student.query.order_by(Student.created_at.desc()).all()
    themes = Theme.query.all()
    return render_template('admin/convocar.html', students=students, themes=themes)


@admin_bp.route('/convocar/<int:id>/toggle', methods=['POST'])
@login_required
@admin_required
def convocar_toggle(id):
    """Alterna o status de convocação de um aluno."""
    student = Student.query.get_or_404(id)
    student.convened = not student.convened
    db.session.commit()
    status = 'convocado' if student.convened else 'desconvocado'
    flash(f'{student.name} {status} com sucesso!', 'success')
    return redirect(url_for('admin.convocar_page'))


@admin_bp.route('/convocar/<int:id>/tema', methods=['POST'])
@login_required
@admin_required
def convocar_set_theme(id):
    """Define o tema/debate ao qual o aluno será convocado."""
    from models.delegation import Delegation
    from models.theme import Theme
    student = Student.query.get_or_404(id)
    theme_id = request.form.get('theme_id', type=int)
    theme = Theme.query.get(theme_id) if theme_id else None

    if student.delegation:
        student.delegation.theme_id = theme.id if theme else None
    else:
        delegation = Delegation(committee=theme.name if theme else None, theme_id=theme.id if theme else None)
        db.session.add(delegation)
        db.session.flush()
        student.delegation_id = delegation.id

    student.convened = True
    db.session.commit()
    flash(f'{student.name} convocado para {theme.name if theme else "nenhum tema"}!', 'success')
    return redirect(url_for('admin.convocar_page'))


# ══════════════════════════════════════════════════════════════
#  DESIGNAR PAÍS/TEMA/DUPLA (Step 2)
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/alunos/<int:id>/designar', methods=['GET', 'POST'])
@login_required
@admin_required
def student_assign(id):
    """Step 2: atribui país, tema e dupla a um aluno existente."""
    from models.delegation import Delegation
    from models.theme import Theme

    student = Student.query.get_or_404(id)

    if request.method == 'POST':
        country  = request.form.get('country', '').strip()
        flag     = request.form.get('flag', '').strip()
        flag_url = request.form.get('flag_url', '').strip()
        committee = request.form.get('committee', '').strip()
        pair_name = request.form.get('pair_name', '').strip()

        if not country:
            flash('O país é obrigatório.', 'error')
            return render_template('admin/student_assign.html', student=student)

        # Reuse or create delegation
        deleg = Delegation.query.filter_by(user_id=student.user_id).first()
        if not deleg:
            ins = Inscription.query.filter_by(email=student.email, status='approved').first()
            if not ins:
                flash('Inscrição não encontrada para este aluno.', 'error')
                return redirect(url_for('admin.students_list'))

            deleg = Delegation(
                inscription_id=ins.id,
                user_id=student.user_id,
            )
            db.session.add(deleg)
            db.session.flush()

        deleg.country      = country
        deleg.country_flag = flag
        deleg.flag_url     = flag_url
        deleg.committee    = committee
        deleg.pair_name    = pair_name
        db.session.flush()

        student.delegation_id = deleg.id
        db.session.commit()

        flash(f'🌍 {country} designado para {student.name}!', 'success')
        return redirect(url_for('admin.students_list'))

    return render_template('admin/student_assign.html', student=student)


# ══════════════════════════════════════════════════════════════
#  CONTROLE DE FASE DO EVENTO
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/fase/<string:phase>', methods=['POST'])
@login_required
@admin_required
def set_phase(phase):
    """Altera a fase global do evento (pre / during / post)."""
    allowed = ('pre', 'during', 'post')
    if phase not in allowed:
        flash('Fase inválida.', 'error')
    else:
        EventConfig.set_phase(phase)
        flash(f'Fase do evento alterada para: {phase}.', 'success')
    return redirect(url_for('admin.dashboard'))


# ══════════════════════════════════════════════════════════════
#  CHAMADA / LISTA DE PRESENÇA
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/chamada')
@login_required
@admin_required
def chamada_panel():
    """Painel de chamada — admin marca presença de cada delegação."""
    committee_filter = request.args.get('committee', 'all')
    
    # Busca comitês distintos direto do banco
    committees_query = db.session.query(Delegation.committee).filter(
        Delegation.committee.isnot(None), 
        Delegation.committee != ''
    ).distinct().all()
    available_committees = sorted([c[0] for c in committees_query])

    q = Delegation.query
    if committee_filter != 'all':
        q = q.filter_by(committee=committee_filter)
    delegations = q.order_by(Delegation.country).all()
    
    return render_template('admin/chamada.html',
                           delegations=delegations,
                           committee_filter=committee_filter,
                           available_committees=available_committees)


@admin_bp.route('/delegacoes/<int:id>/presenca/<string:status>', methods=['POST'])
@login_required
@admin_required
def set_presence(id, status):
    """AJAX — atualiza presença e emite via WebSocket para o telão."""
    allowed = ('ausente', 'presente', 'votante')
    if status not in allowed:
        return jsonify({'status': 'error', 'message': 'Status inválido'}), 400

    deleg = Delegation.query.get_or_404(id)
    deleg.presence_status = status
    db.session.commit()

    # Emite atualização individual para o telão
    socketio.emit('chamada_update', {
        'id':         deleg.id,
        'country':    deleg.country or '?',
        'flag':       deleg.country_flag or '',
        'flag_url':   deleg.flag_url or '',
        'committee':  deleg.committee or '',
        'status':     status,
    }, room='telao')

    return jsonify({'status': 'success', 'presence': status})


@admin_bp.route('/chamada/telao', methods=['POST'])
@login_required
@admin_required
def chamada_control_screen():
    """Controla exibição da chamada no telão público."""
    data   = request.get_json(silent=True) or {}
    action = data.get('action', 'show')

    if action == 'show':
        committee_filter = data.get('committee', 'all')
        q = Delegation.query
        if committee_filter != 'all':
            q = q.filter_by(committee=committee_filter)
        delegations = q.order_by(Delegation.country).all()

        payload = {
            'committee': committee_filter,
            'delegations': [{
                'id':         d.id,
                'country':    d.country or '?',
                'flag':       d.country_flag or '',
                'flag_url':   d.flag_url or '',
                'committee':  d.committee or '',
                'status':     d.presence_status or 'ausente',
            } for d in delegations],
        }
        socketio.emit('chamada_show', payload, room='telao')
    else:
        socketio.emit('chamada_hide', {}, room='telao')

    return jsonify({'status': 'success', 'action': action})


# ══════════════════════════════════════════════════════════════
#  DOCUMENTOS (enviados pelo admin para os delegados)
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/documentos')
@login_required
@admin_required
def documentos_list():
    """Lista todos os documentos enviados."""
    from models.theme import Theme
    documentos = Document.query.order_by(Document.created_at.desc()).all()
    return render_template('admin/documentos_list.html', documentos=documentos)


@admin_bp.route('/documentos/enviar', methods=['POST'])
@login_required
@admin_required
def documento_enviar():
    """Faz upload de um novo documento."""
    title = request.form.get('title', '').strip()
    if not title:
        flash('O título é obrigatório.', 'error')
        return redirect(url_for('admin.documentos_list'))

    description = request.form.get('description', '').strip()
    theme_id = request.form.get('theme_id', '').strip()
    theme_id = int(theme_id) if theme_id else None
    category = request.form.get('category', 'guias').strip()

    file = request.files.get('file')
    if not file or not file.filename:
        flash('Nenhum arquivo selecionado.', 'error')
        return redirect(url_for('admin.documentos_list'))

    ext = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
    if ext not in ('pdf', 'doc', 'docx'):
        flash('Formato permitido: PDF, DOC, DOCX.', 'error')
        return redirect(url_for('admin.documentos_list'))

    from config import Config
    upload_dir = os.path.join(Config.UPLOAD_FOLDER, 'documentos')
    os.makedirs(upload_dir, exist_ok=True)

    safe_name = f'doc_{datetime.utcnow().strftime("%Y%m%d%H%M%S")}_{file.filename}'
    filepath = os.path.join(upload_dir, safe_name)
    file.save(filepath)

    doc = Document(
        title=title,
        description=description,
        file_path=filepath,
        category=category,
        theme_id=theme_id,
    )
    db.session.add(doc)
    db.session.commit()
    flash(f'Documento "{title}" enviado com sucesso!', 'success')
    return redirect(url_for('admin.documentos_list'))


@admin_bp.route('/documentos/<int:id>/download')
@login_required
@admin_required
def documento_download(id):
    """Download de um documento."""
    doc = Document.query.get_or_404(id)
    if not os.path.isfile(doc.file_path):
        flash('Arquivo não encontrado no servidor.', 'error')
        return redirect(url_for('admin.documentos_list'))
    return send_file(
        doc.file_path,
        as_attachment=True,
        download_name=doc.filename(),
    )


@admin_bp.route('/documentos/<int:id>/deletar', methods=['POST'])
@login_required
@admin_required
def documento_deletar(id):
    """Deleta um documento."""
    doc = Document.query.get_or_404(id)
    if os.path.isfile(doc.file_path):
        os.remove(doc.file_path)
    db.session.delete(doc)
    db.session.commit()
    flash('Documento deletado.', 'info')
    return redirect(url_for('admin.documentos_list'))


# ══════════════════════════════════════════════════════════════
#  INVOCAÇÃO ATIVA DE SESSÕES
# ══════════════════════════════════════════════════════════════

@admin_bp.route('/invocar', methods=['POST'])
@login_required
@admin_required
def invocar_sessao():
    """Redireciona os alunos ativos para a URL fornecida."""
    target_url = request.form.get('target_url', '').strip()
    if not target_url:
        flash('A URL de destino é obrigatória para invocar a sessão.', 'error')
        return redirect(url_for('admin.invocar_page'))
    
    # Emite para todos os alunos na sala 'all_students'
    socketio.emit('invoke_session', {'url': target_url}, room='all_students')
    
    flash(f'Alunos invocados para a sessão: {target_url}', 'success')
    return redirect(url_for('admin.invocar_page'))


@admin_bp.route('/invocar')
@login_required
@admin_required
def invocar_page():
    """Página dedicada para invocar alunos."""
    return render_template('admin/invocar.html')
