# =============================================================
#  SWDL — app.py
# =============================================================

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from flask import Flask
from extensions import db, login_manager, socketio
from config import Config
from flask_cors import CORS

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Inicializa extensões
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Faça login para acessar esta área.'
    CORS(app, resources={r"/api/*": {"origins": "*"}})
    socketio.init_app(app)

    # Handler global para capturar erros 500
    import traceback
    @app.errorhandler(500)
    def internal_error(e):
        logger.error(f'500 error: {e}')
        logger.error(traceback.format_exc())
        db.session.rollback()
        return 'Internal Server Error', 500

    # Registra blueprints
    from routes.auth     import auth_bp
    from routes.admin    import admin_bp
    from routes.api      import api_bp
    from routes.vote     import vote_bp
    from routes.student  import student_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp,   url_prefix='/admin')
    app.register_blueprint(api_bp,     url_prefix='/api')
    app.register_blueprint(vote_bp)
    app.register_blueprint(student_bp)

    # Cria as tabelas se não existirem
    with app.app_context():
        # Importar models para garantir que o SQLAlchemy os conheça
        from models.user import User
        from models.inscription import Inscription
        from models.delegation import Delegation
        from models.news import News
        from models.agenda import AgendaItem
        from models.vote import VoteSession, Vote
        from models.theme import Theme
        from models.document import Document
        from models.student import Student
        from models.participation import ParticipationHistory
        from models.event_config import EventConfig
        from models.system_config import SystemConfig

        db.create_all()
        _run_migrations(app)
        _seed_admin(app)

    return app


def _run_migrations(app):
    """Migration: adiciona colunas novas em tabelas existentes."""
    with app.app_context():
        import sqlalchemy as sa
        inspector = sa.inspect(db.engine)
        conn = db.engine.connect()

        import re as _re
        is_pg = db.engine.dialect.name == 'postgresql'

        migs = [
            ('delegations', 'theme_id', 'INTEGER REFERENCES themes(id)'),
            ('news', 'slug', 'VARCHAR(100)'),
            ('news', 'excerpt', 'VARCHAR(300)'),
            ('news', 'cover_image', 'VARCHAR(300)'),
            ('news', 'updated_at', 'TIMESTAMP' if is_pg else 'DATETIME'),
            ('news', 'is_crisis', 'BOOLEAN'),
            ('news', 'committee', 'VARCHAR(30)'),
            ('students', 'read_only', 'BOOLEAN DEFAULT 0'),
            ('students', 'adapted_device', 'BOOLEAN DEFAULT 0'),
            ('students', 'certificate_hash', 'VARCHAR(128)'),
            ('students', 'certificate_url', 'VARCHAR(500)'),
            ('students', 'certificate_released', 'BOOLEAN DEFAULT 0'),
            ('students', 'convened', 'BOOLEAN DEFAULT 0'),
            ('documents', 'category', "VARCHAR(50) DEFAULT 'guias'"),
            ('delegations', 'flag_url', 'VARCHAR(300)'),
            ('delegations', 'presence_status', "VARCHAR(20) DEFAULT 'ausente'"),
            ('delegations', 'flag_animation', 'BOOLEAN DEFAULT 1'),
        ]

        for table, col, col_type in migs:
            try:
                cols = [c['name'] for c in inspector.get_columns(table)]
                if col not in cols:
                    if is_pg:
                        stmt = f'ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {col_type}'
                    else:
                        stmt = f'ALTER TABLE {table} ADD COLUMN {col} {col_type}'
                    conn.execute(sa.text(stmt))
                    conn.commit()
                    print(f'[MIGRATION] Coluna {table}.{col} criada.')
            except Exception:
                conn.rollback()

        conn.close()


def _seed_admin(app):
    from models.user import User
    from models.event_config import EventConfig
    with app.app_context():
        if not User.query.filter_by(email='admin@swdl.com').first():
            admin = User(
                name='Administrador SWDL',
                email='admin@swdl.com',
                role='admin'
            )
            admin.set_password('swdl2025')
            db.session.add(admin)
            db.session.commit()
            print('[SWDL] Admin padrão criado → admin@swdl.com / swdl2025')

        # Garante que o EventConfig existe
        if not EventConfig.query.first():
            db.session.add(EventConfig(phase='pre'))
            db.session.commit()
            print('[SWDL] EventConfig criado (fase: pre).')


if __name__ == '__main__':
    app = create_app()
    socketio.run(app, debug=True, port=5000, allow_unsafe_werkzeug=True)