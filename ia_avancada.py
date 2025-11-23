import sqlite3
import os
from datetime import datetime, timedelta


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH_DEFAULT = os.path.join(BASE_DIR, "estoque.db")


def _module_info():
    return {
        "name": "ia_avancada",
        "db_path": DB_PATH_DEFAULT,
        "functions": [
            "recommend_purchases",
            "risk_of_shortage",
            "demand_seasonality",
            "generate_purchase_list",
            "trend_detection",
            "advanced_forecast",
            "save_df_to_excel"
        ]
    }


def load_data(db_path=DB_PATH_DEFAULT):
    """Carrega produtos e movimentações do banco sqlite."""
    import pandas as pd
    conn = sqlite3.connect(db_path)
    df_prod = pd.read_sql_query("SELECT * FROM produtos", conn)
    df_mov = pd.read_sql_query("SELECT * FROM movimentacoes", conn)
    conn.close()

    if not df_mov.empty and "data_hora" in df_mov.columns:
        df_mov["data_hora"] = pd.to_datetime(df_mov["data_hora"])

    return df_prod, df_mov


def daily_consumption(df_mov, produto_id):
    """Série de consumo diário (somente saídas) para um produto."""
    import pandas as pd

    movs = df_mov[(df_mov["produto_id"] == produto_id) & (df_mov["tipo"] == "saida")].copy()

    if movs.empty:
        return pd.Series(dtype=float)

    movs["date"] = movs["data_hora"].dt.date

    s = movs.groupby("date")["quantidade"].sum().sort_index()
    return s



def recommend_purchases(horizon_days=14, safety_days=7, db_path=DB_PATH_DEFAULT):
    """Calcula quanto comprar para cada produto."""
    import numpy as np
    import pandas as pd

    df_prod, df_mov = load_data(db_path)

    resultados = []
    for _, p in df_prod.iterrows():
        pid = p["id"]
        estoque = int(p["quantidade"])
        s = daily_consumption(df_mov, pid)

        consumo_medio = s.mean() if not s.empty else 0
        demanda_horiz = consumo_medio * horizon_days
        demanda_seg = consumo_medio * safety_days
        necessario = max(0, int((demanda_horiz + demanda_seg) - estoque))

        resultados.append({
            "produto_id": pid,
            "produto": p["nome"],
            "estoque_atual": estoque,
            "consumo_medio_diario": round(consumo_medio, 3),
            "demanda_horizonte": round(demanda_horiz, 3),
            "demanda_seguranca": round(demanda_seg, 3),
            "necessario_total": necessario,
            "comprar_agora": necessario
        })

    return pd.DataFrame(resultados).sort_values("necessario_total", ascending=False)



def risk_of_shortage(horizon_days=14, n_sim=2000, db_path=DB_PATH_DEFAULT, random_state=42):
    """Simula probabilidade de faltar dentro do horizonte usando Poisson bootstrap."""
    import numpy as np
    import pandas as pd

    np.random.seed(random_state)
    df_prod, df_mov = load_data(db_path)

    results = []
    for _, p in df_prod.iterrows():
        pid = p["id"]
        estoque = int(p["quantidade"])

        s = daily_consumption(df_mov, pid)

        if s.empty:
            results.append({"produto_id": pid, "produto": p["nome"], "estoque": estoque, "prob_falta": 0.0})
            continue

        lam = max(0.0001, s.mean())
        faltas = 0

        for _ in range(n_sim):
            demandas = np.random.poisson(lam, horizon_days)
            if demandas.sum() >= estoque:
                faltas += 1

        results.append({
            "produto_id": pid,
            "produto": p["nome"],
            "estoque": estoque,
            "prob_falta": round(faltas / n_sim, 4)
        })

    return pd.DataFrame(results).sort_values("prob_falta", ascending=False)



def demand_seasonality(db_path=DB_PATH_DEFAULT):
    import pandas as pd

    df_prod, df_mov = load_data(db_path)
    if df_mov.empty:
        return None

    df_mov["date"] = df_mov["data_hora"].dt.date
    daily = df_mov[df_mov["tipo"] == "saida"].groupby(["produto_id", "date"])["quantidade"].sum().reset_index()

    weekday = daily.copy()
    weekday["weekday"] = pd.to_datetime(weekday["date"]).dt.weekday
    weekday = weekday.groupby(["produto_id", "weekday"])["quantidade"].mean().reset_index()

    month = daily.copy()
    month["month"] = pd.to_datetime(month["date"]).dt.month
    month = month.groupby(["produto_id", "month"])["quantidade"].mean().reset_index()

    return {"weekday": weekday, "month": month}



def generate_purchase_list(horizon_days=14, safety_days=7, min_order=1, db_path=DB_PATH_DEFAULT, filename=None):
    import numpy as np

    df_rec = recommend_purchases(horizon_days, safety_days, db_path)
    df_rec["comprar_agora_lote"] = df_rec["comprar_agora"].apply(
        lambda x: int(np.ceil(x / min_order) * min_order) if x > 0 else 0
    )

    df_list = df_rec[df_rec["comprar_agora_lote"] > 0].copy()

    if filename:
        save_df_to_excel(df_list, filename)

    return df_list



def trend_detection(window_days=60, db_path=DB_PATH_DEFAULT):
    import numpy as np
    import pandas as pd

    try:
        from sklearn.linear_model import LinearRegression
    except:
        LinearRegression = None

    df_prod, df_mov = load_data(db_path)
    hoje = datetime.now().date()
    start = hoje - timedelta(days=window_days)

    results = []
    for _, p in df_prod.iterrows():
        pid = p["id"]
        s = daily_consumption(df_mov, pid)
        s = s[s.index >= start]

        if s.empty or LinearRegression is None:
            results.append({"produto_id": pid, "produto": p["nome"], "slope": 0.0, "tag": "insufficient"})
            continue

        x = np.arange(len(s)).reshape(-1, 1)
        y = s.values.reshape(-1, 1)

        model = LinearRegression().fit(x, y)
        slope = float(model.coef_[0][0])

        if slope > 0.01:
            tag = "rising"
        elif slope < -0.01:
            tag = "falling"
        else:
            tag = "stable"

        results.append({
            "produto_id": pid,
            "produto": p["nome"],
            "slope": round(slope, 6),
            "tag": tag
        })

    return pd.DataFrame(results)



def advanced_forecast(produto_id, days_ahead=14, db_path=DB_PATH_DEFAULT, use_lstm=False):
    import numpy as np
    import pandas as pd

    try:
        from sklearn.ensemble import RandomForestRegressor
    except:
        RandomForestRegressor = None

    df_prod, df_mov = load_data(db_path)
    s = daily_consumption(df_mov, produto_id)

    if s.empty:
        return pd.Series(dtype=float)

    idx = pd.date_range(s.index.min(), s.index.max())
    s_full = s.reindex(idx.date, fill_value=0)
    s_full.index = pd.to_datetime(s_full.index)

    series = s_full.copy()

    # Se não tiver sklearn
    if RandomForestRegressor is None:
        last_mean = series.tail(7).mean()
        future_idx = pd.date_range(series.index[-1] + timedelta(days=1), periods=days_ahead)
        return pd.Series([last_mean] * days_ahead, index=future_idx)

    # Preparar dados
    df = pd.DataFrame({"y": series.values}, index=series.index)

    for lag in range(1, 8):
        df[f"lag_{lag}"] = df["y"].shift(lag)

    df = df.dropna()

    if df.empty:
        last_mean = series.tail(7).mean()
        future_idx = pd.date_range(series.index[-1] + timedelta(days=1), periods=days_ahead)
        return pd.Series([last_mean] * days_ahead, index=future_idx)

    X = df[[c for c in df.columns if c.startswith("lag_")]]
    y = df["y"]

    model = RandomForestRegressor(n_estimators=100, random_state=42)
    model.fit(X, y)

    last_row = df.iloc[-1][X.columns].tolist()
    preds = []

    for _ in range(days_ahead):
        p = model.predict([last_row])[0]
        preds.append(round(float(p), 3))
        last_row = last_row[1:] + [p]

    future_idx = pd.date_range(series.index[-1] + timedelta(days=1), periods=days_ahead)
    return pd.Series(preds, index=future_idx)


def save_df_to_excel(df, filename="saida.xlsx"):
    df.to_excel(filename, index=False)
    return os.path.abspath(filename)
