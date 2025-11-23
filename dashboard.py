
import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import io
from pathlib import Path
import ia_avancada as ia
from datetime import datetime

# --------------------------------------------------
# CONFIG STREAMLIT
# --------------------------------------------------
st.set_page_config(
    page_title="Dashboard Inteligente — PRO",
    layout="wide",
    page_icon="📦"
)

# --------------------------------------------------
# CONFIG DO BANCO (USA O estoque.db DA MESMA PASTA)
# --------------------------------------------------
BASE_DIR = Path(__file__).parent
DEFAULT_DB = BASE_DIR / "estoque.db"

st.sidebar.title("Configurações")

use_uploaded = st.sidebar.checkbox("Usar arquivo .db personalizado", value=False)
uploaded_db = None

if use_uploaded:
    uploaded_db = st.sidebar.file_uploader("Enviar arquivo .db", type=["db", "sqlite", "sqlite3"])

if uploaded_db is not None:
    DB_PATH = BASE_DIR / "temp_uploaded.db"
    with open(DB_PATH, "wb") as f:
        f.write(uploaded_db.getvalue())
else:
    DB_PATH = DEFAULT_DB

st.sidebar.markdown(f"**Banco atual:** `{DB_PATH}`")

# --------------------------------------------------
# FUNÇÃO DE CONEXÃO (COM WAL PARA EVITAR LOCK)
# --------------------------------------------------
def get_conn(path=DB_PATH):
    conn = sqlite3.connect(str(path), check_same_thread=False)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
    except:
        pass
    return conn

# --------------------------------------------------
# CACHES OTIMIZADOS
# --------------------------------------------------
@st.cache_data(ttl=20)
def load_produtos(path):
    conn = get_conn(path)
    try:
        df = pd.read_sql_query("SELECT * FROM produtos", conn)
    finally:
        conn.close()
    return df

@st.cache_data(ttl=20)
def load_mov(path):
    conn = get_conn(path)
    try:
        df = pd.read_sql_query("SELECT * FROM movimentacoes", conn)
    finally:
        conn.close()
    if not df.empty and "data_hora" in df.columns:
        df["data_hora"] = pd.to_datetime(df["data_hora"])
    return df

# Export helpers
def export_csv(df):
    return df.to_csv(index=False).encode()

def export_excel(df):
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="dados")
    return out.getvalue()

# --------------------------------------------------
# CARREGAMENTO
# --------------------------------------------------
try:
    df_prod = load_produtos(DB_PATH)
    df_mov = load_mov(DB_PATH)
except Exception as e:
    st.error(f"Erro ao carregar banco: {e}")
    df_prod = pd.DataFrame()
    df_mov = pd.DataFrame()

if st.sidebar.button("Recarregar dados"):
    load_produtos.clear()
    load_mov.clear()
    st.experimental_rerun()

# --------------------------------------------------
# HEADER
# --------------------------------------------------
st.markdown("""
<style>
.big-title { font-size:35px; font-weight:700; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="big-title">📦 Dashboard Inteligente — PRO</div>', unsafe_allow_html=True)
st.caption("Sistema profissional com IA integrada — sem erros")

# --------------------------------------------------
# MENU
# --------------------------------------------------
menu = st.sidebar.selectbox("Menu", [
    "Visão Geral",
    "Produtos",
    "Movimentações",
    "IA — Recomendações",
    "IA — Previsão",
    "IA — Risco de Falta",
    "IA — Tendências",
    "IA — Sazonalidade",
])

# --------------------------------------------------
# VISÃO GERAL
# --------------------------------------------------
if menu == "Visão Geral":
    st.subheader("📊 Resumo do Estoque")

    col1, col2, col3, col4 = st.columns(4)

    total_qtd = df_prod["quantidade"].sum() if not df_prod.empty else 0
    total_valor = (df_prod["quantidade"] * df_prod["preco_unitario"]).sum() if not df_prod.empty else 0
    baixo = len(df_prod[df_prod["quantidade"] <= 5])

    col1.metric("Quantidade total", total_qtd)
    col2.metric("Valor total", f"R$ {total_valor:,.2f}")
    col3.metric("Produtos cadastrados", len(df_prod))
    col4.metric("Estoque baixo", baixo)

    st.divider()
    st.subheader("Movimentações Recentes")

    if df_mov.empty:
        st.info("Nenhuma movimentação registrada.")
    else:
        st.dataframe(df_mov.sort_values("data_hora", ascending=False).head(100), use_container_width=True)

# --------------------------------------------------
# PRODUTOS
# --------------------------------------------------
elif menu == "Produtos":
    st.subheader("📦 Produtos")
    if df_prod.empty:
        st.warning("Nenhum produto cadastrado.")
    else:
        st.dataframe(df_prod, use_container_width=True)
        st.download_button("Baixar CSV", export_csv(df_prod), "produtos.csv")
        st.download_button("Baixar Excel", export_excel(df_prod), "produtos.xlsx")

# --------------------------------------------------
# MOVIMENTAÇÕES
# --------------------------------------------------
elif menu == "Movimentações":
    st.subheader("📜 Histórico de Movimentações")
    if df_mov.empty:
        st.warning("Sem movimentações.")
    else:
        st.dataframe(df_mov.sort_values("data_hora", ascending=False), use_container_width=True)

# --------------------------------------------------
# IA — RECOMENDAÇÕES
# --------------------------------------------------
elif menu == "IA — Recomendações":
    st.subheader("🛒 Sugestões de Compras (IA)")

    h = st.number_input("Dias de horizonte", 1, 365, 14)
    s = st.number_input("Dias de segurança", 0, 365, 7)

    df = ia.recommend_purchases(horizon_days=h, safety_days=s, db_path=str(DB_PATH))

    if df.empty:
        st.info("Sem recomendações suficientes.")
    else:
        st.dataframe(df, use_container_width=True)
        st.download_button("Baixar CSV", export_csv(df), "recomendacoes.csv")

# --------------------------------------------------
# IA — PREVISÃO
# --------------------------------------------------
elif menu == "IA — Previsão":
    st.subheader("🔮 Previsão de Consumo (IA)")

    if df_prod.empty:
        st.warning("Nenhum produto cadastrado.")
    else:
        pid = st.selectbox("Produto", df_prod["id"])
        dias = st.number_input("Dias de previsão", 1, 60, 14)

        _, mov = ia.load_data(str(DB_PATH))
        serie = ia.daily_consumption(mov, pid)

        if serie.empty:
            st.warning("Sem histórico para esse produto.")
        else:
            preds = ia.advanced_forecast(pid, dias, db_path=str(DB_PATH))

            hist = serie.copy()
            hist.index = pd.to_datetime(hist.index)

            df_hist = pd.DataFrame({"data": hist.index, "valor": hist.values, "tipo": "Histórico"})
            df_pred = pd.DataFrame({"data": preds.index, "valor": preds.values, "tipo": "Previsão"})

            df_plot = pd.concat([df_hist, df_pred])

            fig = px.line(df_plot, x="data", y="valor", color="tipo", markers=True)
            st.plotly_chart(fig, use_container_width=True)

# --------------------------------------------------
# IA — RISCO DE FALTA
# --------------------------------------------------
elif menu == "IA — Risco de Falta":
    st.subheader("⚠️ Risco de Falta (IA)")

    if df_prod.empty:
        st.warning("Nenhum produto cadastrado.")
    else:
        dias = st.number_input("Dias de projeção", 1, 60, 14)

        df = ia.risk_of_shortage(days=dias, db_path=str(DB_PATH))

        if df.empty:
            st.info("Nenhum risco detectado.")
        else:
            st.dataframe(df, use_container_width=True)
            st.download_button("Baixar CSV", export_csv(df), "risco_falta.csv")

