"""Smoke test for the documented public SQLite export entry point."""

from __future__ import annotations

import sqlite3

from scripts.export.export_all_to_sqlite import export_all


def test_export_all_uses_live_readers_and_normalizer(tmp_path):
    data_dir = tmp_path / "data"
    shop = data_dir / "dev_demo"
    shop.mkdir(parents=True)
    (shop / "orders.csv").write_text("mã,số tiền\n001,125\n", encoding="utf-8")
    output_dir = tmp_path / "output" / "public_test"

    export_all(data_dir, output_dir)

    with sqlite3.connect(output_dir / "dev_demo.sqlite") as connection:
        assert connection.execute('SELECT mã, số_tiền FROM orders').fetchall() == [("001", 125)]
    with sqlite3.connect(output_dir.parent / "public_test_all.sqlite") as connection:
        assert connection.execute('SELECT COUNT(*) FROM dev_demo_orders').fetchone() == (1,)
