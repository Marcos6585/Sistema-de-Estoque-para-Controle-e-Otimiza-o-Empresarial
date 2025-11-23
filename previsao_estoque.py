import sqlite3
import pandas as pd
from datetime import datetime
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

def prever_estoque(df_prod, df_mov):
    resultados = []

    for _, produto in df_prod.iterrows():
        prod_id = produto["id"]
        qtd_atual = produto["quantidade"]

        movs = df_mov[
            (df_mov["produto_id"] == prod_id)
            & (df_mov["tipo"] == "saida")
        ]

        if movs.empty:
            resultados.append([produto["nome"], qtd_atual, "Sem dados", "—"])
            continue

        movs["data_hora"] = pd.to_datetime(movs["data_hora"])
        movs_por_dia = movs.groupby(movs["data_hora"].dt.date)["quantidade"].sum()
        consumo_medio = movs_por_dia.mean()

        if consumo_medio <= 0:
            resultados.append([produto["nome"], qtd_atual, "Sem consumo registrado", "—"])
            continue

        dias_restantes = qtd_atual / consumo_medio

        resultados.append([
            produto["nome"],
            qtd_atual,
            round(consumo_medio, 2),
            round(dias_restantes, 1)
        ])

    df_final = pd.DataFrame(resultados, columns=[
        "Produto", "Quantidade Atual", "Consumo Médio por Dia", "Dias Restantes"
    ])

    return df_final


def gerar_excel_previsoes(nome_arquivo="previsoes_estoque.xlsx"):
    df_prod = carregar_produtos()
    df_mov = carregar_movimentacoes()

    if df_prod.empty or df_mov.empty:
        raise Exception("Banco de dados sem registros suficientes.")

    df_res = prever_estoque(df_prod, df_mov)

    wb = Workbook()
    ws = wb.active
    ws.title = "Previsões"

    ws.append(list(df_res.columns))

    for row in df_res.itertuples(index=False, name=None):
        ws.append(list(row))

    wb.save(nome_arquivo)
    return nome_arquivo


if __name__ == "__main__":
    print("Gerando arquivo de previsões...")
    caminho = gerar_excel_previsoes()
    print("Arquivo gerado:", caminho)
