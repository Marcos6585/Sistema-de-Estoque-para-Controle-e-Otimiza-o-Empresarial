import sqlite3
import pandas as pd
from datetime import datetime
from sklearn.cluster import KMeans
from openpyxl import Workbook

DB_PATH = "estoque.db"

def carregar_produtos():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM produtos", conn)
    conn.close()
    return df

def carregar_movimentacoes():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT * FROM movimentacoes", conn)
    conn.close()
    return df

def calcular_giro(df_mov):
    df_mov = df_mov[df_mov["tipo"] == "saida"]
    df_mov["data_hora"] = pd.to_datetime(df_mov["data_hora"])
    giro = df_mov.groupby("produto_id")["quantidade"].sum()
    return giro

def limite_inteligente(df_prod, df_mov):

    giro = calcular_giro(df_mov)

    df_prod["giro_total"] = df_prod["id"].apply(lambda x: giro[x] if x in giro else 0)

    # dados para o modelo
    X = df_prod[["giro_total", "quantidade"]]

    # Evita erro caso tenha poucos produtos
    n_clusters = 3 if len(df_prod) >= 3 else len(df_prod)

    modelo = KMeans(n_clusters=n_clusters, random_state=42)
    df_prod["cluster"] = modelo.fit_predict(X)

    # cria limite recomendado com base no cluster
    limites = {
        0: 5,     # baixo giro
        1: 15,    # médio giro
        2: 40     # alto giro
    }

    df_prod["limite_recomendado"] = df_prod["cluster"].apply(lambda x: limites.get(x, 5))

    return df_prod[[
        "nome",
        "quantidade",
        "giro_total",
        "cluster",
        "limite_recomendado"
    ]]

def gerar_excel_limite(nome_arquivo="limite_inteligente.xlsx"):
    df_prod = carregar_produtos()
    df_mov = carregar_movimentacoes()

    if df_prod.empty:
        raise Exception("Nenhum produto para analisar.")

    if df_mov.empty:
        raise Exception("Nenhuma movimentação registrada.")

    df_res = limite_inteligente(df_prod, df_mov)

    wb = Workbook()
    ws = wb.active
    ws.title = "Limite Inteligente"

    ws.append(list(df_res.columns))

    for row in df_res.itertuples(index=False, name=None):
        ws.append(list(row))

    wb.save(nome_arquivo)
    return nome_arquivo

if __name__ == "__main__":
    print("Gerando limites inteligentes...")
    caminho = gerar_excel_limite()
    print("Arquivo gerado:", caminho)
