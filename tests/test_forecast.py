import numpy as np
import pytest

from sql_layer import forecast, warehouse


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("f") / "f.db")
    warehouse.build_warehouse("data/dirty_sales.csv", path)
    return path


def test_features_do_not_leak_the_target():
    y = np.arange(1.0, 30.0)
    a = forecast._features(y, 15)
    y2 = y.copy(); y2[15] = 9999.0       # change the value we are predicting
    y2[16:] = -1.0                        # and everything after it
    assert forecast._features(y2, 15) == a


def test_backtest_never_sees_future(db):
    s = forecast.weekly_series(db).values
    full = forecast.backtest(s, "ridge", 5)
    changed = s.copy(); changed[-1] = 1e9   # corrupt ONLY the last week
    again = forecast.backtest(changed, "ridge", 5)
    assert np.allclose(full[:-1], again[:-1])   # earlier predictions unaffected


def test_run_forecast_outputs(db):
    r = forecast.run_forecast(db, test_weeks=8, horizon=6)
    assert set(r["metrics"].model) == set(forecast.MODELS)
    assert r["metrics"].is_best.sum() == 1
    assert len(r["future"]) == 6 and (r["future"].predicted >= 0).all()
    assert (r["future"].lower <= r["future"].predicted).all()
    assert abs(r["metrics"].query("model=='naive'").skill_vs_naive_pct.iloc[0]) < 1e-9


def test_results_are_saved_for_bi(db):
    from sql_layer.db import connect
    forecast.run_forecast(db)
    c = connect(db, read_only=True)
    assert c.execute("SELECT COUNT(*) FROM forecast_metrics").fetchone()[0] == 4
    assert c.execute("SELECT COUNT(*) FROM forecast_results WHERE kind='future'").fetchone()[0] == 8
