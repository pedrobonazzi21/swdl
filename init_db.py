"""
Inicializa o banco de dados em produção.
Executado automaticamente no primeiro deploy.
"""
from app import create_app
from extensions import db

app = create_app()
with app.app_context():
    db.create_all()
    print('✅ Banco de dados inicializado!')