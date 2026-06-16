"""
Inicializa o banco de dados em produção.
Executado automaticamente no primeiro deploy.
"""
from app import create_app
from extensions import db
from sqlalchemy import text

app = create_app()
with app.app_context():
    db.create_all()
    print('[OK] Tabelas criadas/verificadas!')

    # Migrações de colunas que podem não existir em bancos existentes
    engine = db.engine
    dialect = engine.dialect.name

    migracoes = []

    if dialect == 'sqlite':
        migracoes = [
            ("ALTER TABLE delegations ADD COLUMN orador BOOLEAN DEFAULT 0", "orador"),
        ]
    elif dialect == 'postgresql':
        migracoes = [
            ("ALTER TABLE delegations ADD COLUMN IF NOT EXISTS orador BOOLEAN DEFAULT FALSE", "orador"),
        ]

    for sql, nome in migracoes:
        try:
            with engine.connect() as conn:
                conn.execute(text(sql))
                conn.commit()
            print(f'[OK] Coluna {nome} adicionada!')
        except Exception as e:
            print(f'[SKIP] Coluna {nome} ja existe ou erro: {e}')

    print('[OK] Banco de dados pronto!')