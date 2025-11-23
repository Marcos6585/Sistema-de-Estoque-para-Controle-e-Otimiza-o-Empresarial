import os
import shutil
from datetime import datetime
import schedule
import time

DB_NAME = "estoque.db"
PASTA_BACKUP = "backup"

def criar_pasta_backup():
    if not os.path.exists(PASTA_BACKUP):
        os.makedirs(PASTA_BACKUP)

def gerar_backup():
    criar_pasta_backup()

    if not os.path.exists(DB_NAME):
        print("❌ Arquivo estoque.db não encontrado!")
        return

    data = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    nome_backup = f"estoque_{data}.db"
    caminho_backup = os.path.join(PASTA_BACKUP, nome_backup)

    shutil.copy(DB_NAME, caminho_backup)

    print(f"✔ Backup gerado: {caminho_backup}")

def iniciar_backup_diario():
    # Define o horário diário (23:00)
    schedule.every().day.at("23:00").do(gerar_backup)

    print("🔁 Backup automático diário ativado! (todo dia às 23:00)")
    print("➡ Deixe este programa rodando em segundo plano.")

    while True:
        schedule.run_pending()
        time.sleep(1)  # evita uso excessivo de CPU


if __name__ == "__main__":
    iniciar_backup_diario()

