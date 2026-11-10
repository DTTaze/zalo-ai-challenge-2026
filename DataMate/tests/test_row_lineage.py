import pandas as pd

from src.data.row_lineage import audit_normalized_source_rows


def test_normalization_audit_identifies_unreferenced_source_address() -> None:
    raw = pd.DataFrame({"__source_row__": [2, 3, 4]})
    raw.attrs["source"] = {"file": "orders.csv", "sheet": "csv"}
    result = pd.DataFrame({
        "Nguồn file": ["orders.csv", "orders.csv", "orders.csv"],
        "Nguồn sheet": ["csv", "csv", "csv"],
        "Dòng nguồn": [2, 3, 3],
    })

    audit = audit_normalized_source_rows({"orders": raw}, {"sales": result})

    assert audit["orders"] == {
        "source_rows": 3, "referenced_rows": 2, "unreferenced_rows": 1,
        "accounted_without_locator": {}, "unresolved_rows": 1,
        "unresolved_sample": [4], "status": "needs_reason",
    }

    explained = audit_normalized_source_rows(
        {"orders": raw}, {"sales": result},
        [{"file": "orders.csv", "sheet": "csv", "row": 4, "reason": "duplicate"}],
    )
    assert explained["orders"]["accounted_without_locator"] == {"duplicate": 1}
    assert explained["orders"]["unresolved_rows"] == 0
