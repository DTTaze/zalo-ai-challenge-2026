import pandas as pd
import sqlite3

from src.data.column_lineage import attach_source_candidates
from src.data.sqlite_columns import sqlite_column_map
from src.data.sqlite_export import write_business_sqlite, write_combined_sqlite


def test_public_projection_marks_source_headers_as_candidates() -> None:
    source = {
        "orders": {
            "source": {"file": "orders.xlsx", "sheet": "T1"},
            "source_columns": [
                {"position": 1, "header_row": 2, "raw_header": "Amount", "column": "Amount"},
                {"position": 2, "header_row": 2, "raw_header": "Mã", "column": "Mã"},
            ],
        },
        "other": {
            "source": {"file": "other.xlsx", "sheet": "T1"},
            "source_columns": [
                {"position": 1, "header_row": 1, "raw_header": "Amount", "column": "Amount"},
            ],
        },
    }
    output = pd.DataFrame({
        "Nguồn file": ["orders.xlsx"],
        "Thành tiền": [50000],
        "Lãi gộp dòng": [20000],
    })
    manifest = {
        "source": source,
        "tables": {"BanHang": {
            "column_aliases": {"Amount": "Thành tiền"},
            "money_columns": ["Thành tiền", "Lãi gộp dòng"],
        }},
    }

    attach_source_candidates({"BanHang": output}, manifest)

    mapping = {item["column"]: item for item in manifest["tables"]["BanHang"]["column_mapping"]}
    assert mapping["Thành tiền"]["source_candidates"] == [{
        "file": "orders.xlsx", "sheet": "T1", "position": 1,
        "header_row": 2, "raw_header": "Amount",
    }]
    assert mapping["Thành tiền"]["status"] == "source_header_candidate"
    assert mapping["Lãi gộp dòng"]["source_candidates"] == []
    assert mapping["Lãi gộp dòng"]["status"] == "derived_or_unresolved"


def test_sqlite_export_contains_source_mapping_table(tmp_path) -> None:
    table = pd.DataFrame({"Mã dòng chuẩn": [1], "Amount": pd.Series([50000], dtype="Int64")})
    manifest = {
        "business": "dev_999",
        "tables": {"sales": {
            "primary_key": "Mã dòng chuẩn", "money_columns": ["Amount"],
            "column_mapping": [
                {"column": "Mã dòng chuẩn", "status": "derived_or_unresolved", "transform": "generated_row_id", "source_candidates": []},
                {"column": "Amount", "status": "source_header_candidate", "transform": "parse_money", "source_candidates": [{
                    "file": "sales.xlsx", "sheet": "Sheet1", "position": 2,
                    "header_row": 1, "raw_header": "Amount",
                }]},
            ],
        }},
    }
    database = tmp_path / "sales.sqlite"

    write_business_sqlite(database, {"sales": table}, manifest)

    with sqlite3.connect(database) as connection:
        rows = connection.execute(
            "SELECT sql_column, logical_name, origin, source_file, source_header, header_column, transform "
            "FROM column_mapping WHERE table_name = 'sales' ORDER BY logical_name"
        ).fetchall()
        names = sqlite_column_map("dev_999", "sales", table.columns, primary_key="Mã dòng chuẩn")
        assert rows == [
            (names["Amount"], "Amount", "source_header_candidate", "dev_999/sales.xlsx", "Amount", 2, "parse_money"),
            (names["Mã dòng chuẩn"], "Mã dòng chuẩn", "derived_or_unresolved", None, None, None, "generated_row_id"),
        ]

    combined = tmp_path / "combined.sqlite"
    assert write_combined_sqlite(combined, {"dev_999": database}) == 1
    with sqlite3.connect(combined) as connection:
        assert connection.execute("SELECT COUNT(*) FROM column_mapping").fetchone() == (2,)
        assert connection.execute("SELECT transform FROM column_mapping WHERE logical_name = 'Amount'").fetchone() == ("parse_money",)
        assert connection.execute(
            "SELECT COUNT(*) FROM sqlite_schema WHERE type='table' AND name='dev_999_column_mapping'"
        ).fetchone() == (0,)
