import pytest
from sql_layer import dashboard, warehouse


def test_inr_format():
    assert dashboard.inr(25_000_000) == "₹2.50 Cr"
    assert dashboard.inr(250_000) == "₹2.50 L"
    assert dashboard.inr(999) == "₹999"


def test_where_builder_is_parameterised():
    w, p = dashboard.build_where("2025-01-01", "2025-12-31", ["North"], ["Laptop'; DROP TABLE x;--"])
    assert "DROP" not in w and w.count("?") == len(p) == 4


def test_filtered_kpis_match_unfiltered(tmp_path):
    db = str(tmp_path / "d.db")
    warehouse.build_warehouse("data/dirty_sales.csv", db)
    w, p = dashboard.build_where("2025-01-01", "2025-12-31", [], [])
    all_ = dashboard.load_kpis(w, p, db)
    assert all_.orders == 500
    w2, p2 = dashboard.build_where("2025-01-01", "2025-12-31", ["North"], [])
    north = dashboard.load_kpis(w2, p2, db)
    assert 0 < north.orders < 500 and north.revenue < all_.revenue
