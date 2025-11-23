import sqlite3
import pandas as pd
from sklearn.ensemble import IsolationForest
from openpyxl import Workbook
from datetime import datetime

DB_PATH = "estoque.db"

def carregar_movimentacoes():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM movimentacoes", conn)
    conn.close()
    return df

def carregar_produtos():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM produtos", conn)
    conn.close()
    return df

def preparar_dados(df):
    df["data_hora"] = pd.to_datetime(df["data_hora"])
    df["hora"] = df["data_hora"].dt.hour
    df["dia_semana"] = df["data_hora"].dt.weekday
    return df[["quantidade", "hora", "dia_semana"]]

def detectar_anomalias(df):
    X = preparar_dados(df)

    modelo = IsolationForest(contamination=0.10, random_state=42)
    modelo.fit(X)

    df["anomalia"] = modelo.predict(X)

    return df[df["anomalia"] == -1]  # -1 = anomalia

def gerar_excel_suspeitas(nome_arquivo="movimentacoes_suspeitas.xlsx"):
    df_mov = carregar_movimentacoes()
    df_prod = carregar_produtos()

    # junta o nome do produto
    df_final = df_mov.merge(df_prod[["id", "nome"]], left_on="produto_id", right_on="id", how="left")

    suspeitas = detectar_anomalias(df_final)

    wb = Workbook()
    ws = wb.active
    ws.title = "Suspeitas"

    ws.append(list(suspeitas.columns))

    for row in suspeitas.itertuples(index=False, name=None):
        ws.append(list(row))

    wb.save(nome_arquivo)
    return nome_arquivo

if __name__ == "__main__":
    print("Analisando anomalias...")
    caminho = gerar_excel_suspeitas()
    print("Arquivo gerado:", caminho)
