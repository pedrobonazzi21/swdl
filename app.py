# =============================================================
#   SWDL — app.py
# =============================================================
import os
if os.environ.get('FLASK_ENV') == 'production':
    from gevent import monkey
    monkey.patch_all()

from flask import Flask
from extensions import db, login_manager, socketio
from config import Config
from flask_cors import CORS

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Faça login para acessar esta área.'
    
    # CORREÇÃO: Libera CORS para todas as rotas da aplicação (evita bloqueios no telão)
    CORS(app, resources={r"/*": {"origins": "*"}})
    
    # CORREÇÃO: Inicializa o SocketIO permitindo origens cruzadas (WebSocket sem erro de bloqueio)
    socketio.init_app(app, cors_allowed_origins="*")

    from routes.auth     import auth_bp
    from routes.delegate import delegate_bp
    from routes.admin    import admin_bp
    from routes.api      import api_bp
    from routes.vote     import vote_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp,   url_prefix='/admin')
    app.register_blueprint(api_bp,     url_prefix='/api')
    app.register_blueprint(delegate_bp)
    app.register_blueprint(vote_bp)

    with app.app_context():
        db.create_all()
        _seed_admin(app)

    return app


def _seed_admin(app):
    from models.user import User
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


if __name__ == '__main__':
    app = create_app()
    socketio.run(app, debug=True, port=5000, allow_unsafe_werkzeug=True)