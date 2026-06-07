import psycopg2

# 1. Vá na página do Render que você tirou print e copie a "External Database URL"
# 2. Substitua o texto abaixo pela sua URL externa completa
DATABASE_URL = "postgresql://swdl_db_rdfw_user:mSQsyR2SxDDj8FmuA114XHsXIDSVvCvr@dpg-d8f1743eo5us73bbqqr0-a.oregon-postgres.render.com/swdl_db_rdfw"

try:
    print("Conectando ao banco de dados do Render...")
    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()
    
    print("Executando o comando SQL...")
    cur.execute("ALTER TABLE delegations ADD COLUMN presence_status VARCHAR(20) DEFAULT 'ausente';")
    
    # Salva as alterações
    conn.commit()
    print("🚀 Sucesso! A coluna 'presence_status' foi adicionada no banco de produção.")
    
    cur.close()
    conn.close()
except Exception as e:
    print(f"❌ Erro ao aplicar a correção: {e}")