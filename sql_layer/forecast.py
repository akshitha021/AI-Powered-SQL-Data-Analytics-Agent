"""
Weekly revenue forecasting with HONEST evaluation.

Pipeline: SQL aggregates weekly revenue -> 4 models -> walk-forward backtest
(each test week is predicted using ONLY earlier weeks, so there is no data leakage)
-> compared with a naive baseline ("next week = this week") -> best model forecasts ahead.
Results are saved to SQL tables so Power BI can plot them.
"""
import numpy as np
import pandas as pd

from .db import connect, init_schema
from .safe_sql import run_select

LAGS = 4
MODELS = ["naive", "moving_avg_4", "ridge", "random_forest"]
ML_MODELS = ["ridge", "random_forest"]

WEEKLY_SQL = """
SELECT date(d.full_date, 'weekday 0', '-6 days') AS week_start,
       SUM(f.revenue) AS revenue
FROM fact_sales f JOIN dim_date d ON d.date_key = f.date_key
GROUP BY week_start ORDER BY week_start
"""


def weekly_series(db_path=None):
    res = run_select(WEEKLY_SQL, db_path, max_rows=2000)
    if not res["success"]:
        raise RuntimeError(res["message"])
    df = pd.DataFrame(res["rows"])
    if df.empty:
        raise ValueError("Warehouse is empty. Build it first.")
    s = pd.Series(df.revenue.values, index=pd.to_datetime(df.week_start))
    s = s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="7D"), fill_value=0.0)
    s = s.iloc[1:-1]  # first and last weeks are usually partial: drop them
    if len(s) < 20:
        raise ValueError("Need at least 20 full weeks of data to forecast.")
    return s


def _features(y, i):
    """Features for predicting y[i]. Uses ONLY y[i-4 .. i-1]. (Tested for leakage.)"""
    w = y[i - LAGS:i]
    return [y[i - 1], y[i - 2], y[i - 3], y[i - 4], float(np.mean(w))]


def _make(name):
    if name == "ridge":
        from sklearn.linear_model import Ridge
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        return make_pipeline(StandardScaler(), Ridge(alpha=10.0))
    from sklearn.ensemble import RandomForestRegressor
    return RandomForestRegressor(n_estimators=200, min_samples_leaf=3, random_state=0)


def forecast_next(name, history, steps=1):
    """Fit on `history` only, then predict `steps` weeks ahead (recursively)."""
    hist = [float(v) for v in history]
    model = None
    if name in ML_MODELS:
        y = np.array(hist)
        X = np.array([_features(y, j) for j in range(LAGS, len(y))])
        model = _make(name).fit(X, y[LAGS:])
    out = []
    for _ in range(steps):
        y = np.array(hist)
        if name == "naive":
            p = y[-1]
        elif name == "moving_avg_4":
            p = y[-4:].mean()
        else:
            p = float(model.predict([_features(y, len(y))])[0])
        p = max(float(p), 0.0)
        out.append(p)
        hist.append(p)
    return out


def backtest(y, name, test_weeks):
    """Walk-forward: for each of the last `test_weeks`, train on the past only."""
    n = len(y)
    preds = [forecast_next(name, y[:t], 1)[0] for t in range(n - test_weeks, n)]
    return np.array(preds)


def _metrics(actual, pred):
    err = np.abs(actual - pred)
    nz = actual > 0
    return float(err.mean()), float((err[nz] / actual[nz]).mean() * 100)


def run_forecast(db_path=None, test_weeks=8, horizon=8, save=True):
    series = weekly_series(db_path)
    y = series.values.astype(float)
    weeks = series.index
    actual = y[-test_weeks:]
    test_idx = weeks[-test_weeks:]

    preds, rows = {}, []
    for m in MODELS:
        preds[m] = backtest(y, m, test_weeks)
        mae, mape = _metrics(actual, preds[m])
        rows.append({"model": m, "mae": mae, "mape_pct": mape})
    metrics = pd.DataFrame(rows)
    naive_mae = float(metrics.loc[metrics.model == "naive", "mae"].iloc[0])
    metrics["skill_vs_naive_pct"] = (1 - metrics.mae / naive_mae) * 100
    best = metrics.sort_values("mae").iloc[0]["model"]
    metrics["is_best"] = (metrics.model == best).astype(int)

    best_ml = metrics[metrics.model.isin(ML_MODELS)].sort_values("mae").iloc[0]
    if best_ml.mae < naive_mae:
        verdict = (f"{best_ml.model} beats the naive baseline by "
                   f"{best_ml.skill_vs_naive_pct:.1f}% (MAE) on {test_weeks} unseen weeks.")
    else:
        verdict = ("No ML model beat the naive baseline on unseen weeks. Weekly revenue in this "
                   "data is too noisy/short for reliable ML forecasting, so treat forecasts as rough guidance.")

    # Future forecast with the best model + approximate 80% band from its backtest errors
    resid_std = float(np.std(actual - preds[best]))
    future = forecast_next(best, y, horizon)
    future_idx = pd.date_range(weeks[-1] + pd.Timedelta(days=7), periods=horizon, freq="7D")
    fut = pd.DataFrame({"week_start": future_idx.strftime("%Y-%m-%d"), "predicted": future})
    fut["lower"] = (fut.predicted - 1.28 * resid_std).clip(lower=0)
    fut["upper"] = fut.predicted + 1.28 * resid_std

    bt = pd.DataFrame([{"week_start": d.strftime("%Y-%m-%d"), "model": m, "actual": float(a), "predicted": float(p)}
                       for m in MODELS for d, a, p in zip(test_idx, actual, preds[m])])

    if save:
        conn = connect(db_path)
        init_schema(conn)
        with conn:
            conn.execute("DELETE FROM forecast_results")
            conn.execute("DELETE FROM forecast_metrics")
            conn.executemany(
                "INSERT INTO forecast_results(week_start, kind, model, actual, predicted) VALUES (?,?,?,?,?)",
                [(r.week_start, "backtest", r.model, r.actual, r.predicted) for r in bt.itertuples()])
            conn.executemany(
                "INSERT INTO forecast_results(week_start, kind, model, predicted, lower, upper) VALUES (?,?,?,?,?,?)",
                [(r.week_start, "future", best, r.predicted, r.lower, r.upper) for r in fut.itertuples()])
            conn.executemany(
                "INSERT INTO forecast_metrics(model, mae, mape_pct, skill_vs_naive_pct, is_best, test_weeks)"
                " VALUES (?,?,?,?,?,?)",
                [(r.model, r.mae, r.mape_pct, r.skill_vs_naive_pct, int(r.is_best), test_weeks)
                 for r in metrics.itertuples()])
        conn.close()

    history = pd.DataFrame({"week_start": weeks.strftime("%Y-%m-%d"), "revenue": y})
    return {"metrics": metrics, "backtest": bt, "future": fut, "history": history,
            "best_model": best, "verdict": verdict, "weeks_used": len(y), "test_weeks": test_weeks}
