from __future__ import annotations

import csv
import pickle
from pathlib import Path

import openpyxl
import pandas as pd

from src.data.common_normalizer import normalize_common_tables
from src.data.data_store import BusinessStore
from src.data.profiler import _normalize_workshop_tables, compile_business_bundle, load_csv_clean, load_excel_sheet_clean
from src.data.money_columns import is_money_column
from src.data.query_tools import execute_tool


def test_excel_keeps_trailing_column_first_populated_after_row_200() -> None:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["Mã đơn", "Ghi chú"])
    for number in range(1, 202):
        sheet.append([f"HD{number:04}", "muộn" if number == 201 else None])

    frame, _ = load_excel_sheet_clean(sheet, "orders.xlsx", "Sheet1")
    assert frame.loc[200, "Ghi chú"] == "muộn"
    assert frame.attrs["source_columns"][1] == {
        "position": 2, "header_row": 1, "raw_header": "Ghi chú", "column": "Ghi chú"
    }


def test_csv_preserves_late_leading_zero_identifier(tmp_path) -> None:
    path = tmp_path / "customers.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Mã khách", "Giá bán"])
        writer.writerows((str(index), "10,000") for index in range(1, 102))
        writer.writerow(["00102", "20,000"])

    frame, _ = load_csv_clean(path)
    assert frame["Mã khách"].iloc[-1] == "00102"
    assert frame["Mã khách"].iloc[0] == "1"


def test_csv_duplicate_headers_keep_separate_values(tmp_path) -> None:
    path = tmp_path / "orders.csv"
    path.write_text("Mã,Mã,Tiền\nA,B,50k\n", encoding="utf-8")

    frame, _ = load_csv_clean(path)

    assert frame.loc[0, "Mã"] == "A"
    assert frame.loc[0, "Mã_1"] == "B"
    assert frame.attrs["source_columns"][:2] == [
        {"position": 1, "header_row": 1, "raw_header": "Mã", "column": "Mã"},
        {"position": 2, "header_row": 1, "raw_header": "Mã", "column": "Mã_1"},
    ]


def test_duplicate_header_suffix_cannot_collide_with_existing_header(tmp_path) -> None:
    path = tmp_path / "orders.csv"
    path.write_text("Mã,Mã,Mã_1\nA,B,C\n", encoding="utf-8")

    frame, _ = load_csv_clean(path)

    assert list(frame.columns[:3]) == ["Mã", "Mã_1", "Mã_1_1"]
    assert frame.iloc[0, :3].tolist() == ["A", "B", "C"]


def test_common_normalizer_preserves_headers_and_reports_unparseable_money() -> None:
    raw = pd.DataFrame({
        "Mã": ["001", "002", "003"],
        "Tổng tiền": ["50k", "không rõ", None],
        "Ghi chú": [None, None, None],
        "__source_file__": ["orders.csv"] * 3,
        "__sheet__": ["csv"] * 3,
        "__source_row__": [2, 3, 4],
    })

    tables, manifest = normalize_common_tables({"orders": raw})

    result = tables["orders"]
    details = manifest["tables"]["orders"]
    assert list(result.columns) == list(raw.columns)
    assert result["Mã"].tolist() == ["001", "002", "003"]
    assert result["Tổng tiền"].iloc[0] == 50_000
    assert pd.isna(result["Tổng tiền"].iloc[1])
    assert details["invalid_money_rows"]["Tổng tiền"] == [
        {"file": "orders.csv", "sheet": "csv", "row": 3, "value": "không rõ"}
    ]
    assert details["empty_columns"] == ["Ghi chú"]
    assert details["column_mapping"][1] == {
        "column": "Tổng tiền", "source": {}, "source_position": None,
        "source_header_row": None, "source_header": None,
        "transform": "parse_money", "status": "parsed_with_errors",
    }


def test_common_money_role_preserves_status_abbreviation() -> None:
    frame = pd.DataFrame({"TT": ["hoàn thành", "đang giao"], "ĐG": ["50k", "60k"]})

    tables, manifest = normalize_common_tables({"BanHang": frame})

    assert tables["BanHang"]["TT"].tolist() == frame["TT"].tolist()
    assert tables["BanHang"]["ĐG"].tolist() == [50000, 60000]
    details = manifest["tables"]["BanHang"]
    assert details["money_columns"] == ["ĐG"]
    assert details["money_role_review"]["TT"]["reason"] == "low_parse_rate"
    assert details["column_mapping"][0]["transform"] == "identity"


def test_common_money_reports_ambiguous_separator_without_losing_numeric_values() -> None:
    frame = pd.DataFrame({"Tổng tiền": ["1.000", "2,500", "1,25", "1.000.000", 2.675]})

    tables, manifest = normalize_common_tables({"sales": frame})

    assert tables["sales"]["Tổng tiền"].tolist() == [1000.0, 2500.0, 1.25, 1000000.0, 2.675]
    details = manifest["tables"]["sales"]
    assert details["ambiguous_money"]["Tổng tiền"] == {
        "reason": "single_separator_three_digits", "total": 2,
        "tokens": {"1.000": 1, "2,500": 1},
    }
    assert details["column_mapping"][0]["status"] == "ambiguous_parse"


def test_common_quantity_parses_with_source_evidence_and_preserves_codes() -> None:
    frame = pd.DataFrame({
        "Mã hàng": ["001", "002", "003", "004", "005"],
        "Số lượng": ["2 cái", "1,5 kg", "1.000", "4", "không rõ"],
        "__source_file__": ["sales.csv"] * 5,
        "__sheet__": ["csv"] * 5,
        "__source_row__": [2, 3, 4, 5, 6],
    })

    tables, manifest = normalize_common_tables({"sales": frame})

    result = tables["sales"]
    details = manifest["tables"]["sales"]
    assert result["Mã hàng"].tolist() == frame["Mã hàng"].tolist()
    assert result["Số lượng"].iloc[:4].tolist() == [2.0, 1.5, 1000.0, 4.0]
    assert pd.isna(result["Số lượng"].iloc[4])
    assert details["column_mapping"][1]["transform"] == "parse_quantity"
    assert details["column_mapping"][1]["status"] == "parsed_with_errors"
    assert details["quantity_review"]["Số lượng"]["ambiguous_tokens"] == {"1.000": 1}
    assert details["quantity_review"]["Số lượng"]["invalid_rows"] == [
        {"file": "sales.csv", "sheet": "csv", "row": 6, "value": "không rõ"},
    ]


def test_common_quantity_keeps_text_when_numeric_evidence_is_weak() -> None:
    frame = pd.DataFrame({"Số lượng": ["ít", "nhiều", "2 cái"]})

    tables, manifest = normalize_common_tables({"sales": frame})

    assert tables["sales"]["Số lượng"].tolist() == frame["Số lượng"].tolist()
    details = manifest["tables"]["sales"]
    assert details["column_mapping"][0]["transform"] == "identity"
    assert details["quantity_review"]["Số lượng"]["status"] == "insufficient_numeric_evidence"


def test_common_quantity_does_not_treat_fraction_or_percent_as_plain_count() -> None:
    frame = pd.DataFrame({"Số lượng": ["1 cái", "2 cái", "3 cái", "4 cái", "1/2"]})

    tables, manifest = normalize_common_tables({"sales": frame})

    assert pd.isna(tables["sales"]["Số lượng"].iloc[-1])
    assert manifest["tables"]["sales"]["quantity_review"]["Số lượng"]["invalid_rows"][0]["value"] == "1/2"


def test_loader_records_excluded_summary_source_row(tmp_path) -> None:
    path = tmp_path / "orders.csv"
    path.write_text("Mã,Tổng tiền\nA,100\nTổng cộng,100\nB,200\n", encoding="utf-8")

    frame, dropped = load_csv_clean(path)
    _, manifest = normalize_common_tables({"orders": frame})

    assert dropped == 1
    assert frame["__source_row__"].tolist() == [2, 4]
    assert manifest["tables"]["orders"]["removed_rows"] == [
        {"row": 3, "reason": "summary_or_note"}
    ]
    assert manifest["tables"]["orders"]["source_row_audit"] == {
        "records_total": 4, "header_row": 1, "kept": 2, "removed": 1, "unaccounted": 0,
    }


def test_csv_keeps_overflow_fields_and_traces_repeated_header(tmp_path) -> None:
    path = tmp_path / "orders.csv"
    path.write_text("Mã,Tiền\nA,100,ngoài header\nMã,Tiền\nB,200\n", encoding="utf-8")

    frame, _ = load_csv_clean(path)

    assert frame["col_2"].iloc[0] == "ngoài header"
    assert frame["__source_row__"].tolist() == [2, 4]
    assert frame.attrs["source_columns"][2]["raw_header"] is None
    assert frame.attrs["removed_rows"] == [{"row": 3, "reason": "repeated_header"}]


def test_csv_source_row_uses_physical_line_after_multiline_cell(tmp_path) -> None:
    path = tmp_path / "orders.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Mã", "Ghi chú"])
        writer.writerow(["A", "dòng một\ndòng hai"])
        writer.writerow(["B", "sau ô nhiều dòng"])

    frame, _ = load_csv_clean(path)

    assert frame["__source_row__"].tolist() == [2, 4]
    assert frame.loc[0, "Ghi chú"] == "dòng một\ndòng hai"
    assert frame.attrs["source_row_audit"]["unaccounted"] == 0


def test_excel_tracks_pre_header_and_blank_rows() -> None:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["Báo cáo bán hàng", None])
    sheet.append(["Mã", "Tiền"])
    sheet.append(["A", 100])
    sheet.append([None, None])
    sheet.append(["B", 200])

    frame, dropped = load_excel_sheet_clean(sheet, "sales.xlsx", "Sheet1")

    assert dropped == 0
    assert frame["__source_row__"].tolist() == [3, 5]
    assert frame.attrs["removed_rows"] == [
        {"row": 1, "reason": "pre_header"},
        {"row": 4, "reason": "blank"},
    ]
    assert frame.attrs["source_row_audit"] == {
        "records_total": 5, "header_row": 2, "kept": 2, "removed": 2, "unaccounted": 0,
    }


def test_excel_repeated_header_is_traced_and_removed() -> None:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["Mã đơn", "Tiền"])
    sheet.append(["A", 100])
    sheet.append(["Mã đơn", "Tiền"])
    sheet.append(["B", 200])

    frame, _ = load_excel_sheet_clean(sheet, "orders.xlsx", "Sheet1")

    assert frame["Mã đơn"].tolist() == ["A", "B"]
    assert frame["__source_row__"].tolist() == [2, 4]
    assert frame.attrs["removed_rows"] == [{"row": 3, "reason": "repeated_header"}]


def test_workshop_cleanup_uses_columns_and_preserves_unknown_money() -> None:
    tables = {
        "staff": pd.DataFrame({"Họ tên": ["Nguyễn Văn An", "Trần Minh An"]}),
        "repairs": pd.DataFrame({
            "Thợ": ["An", "Linh"],
            "Ngày": ["01/02/2026", "02/02/2026"],
            "Tiền": ["50k", "không rõ"],
        }),
    }
    _normalize_workshop_tables(tables)

    repairs = tables["repairs"]
    assert repairs["Thợ"].tolist() == ["An", "Linh"]
    assert repairs["Ngày"].tolist() == ["2026-02-01", "2026-02-02"]
    assert repairs["Tiền"].iloc[0] == 50_000
    assert pd.isna(repairs["Tiền"].iloc[1])


def test_train_money_headers_use_table_role_for_ambiguous_names() -> None:
    examples = [
        ("biz_110", "danh_sach_hoa_don", "Chưa trả"),
        ("biz_111", "don_hang", "Tổng bill"),
        ("biz_111", "don_hang", "Còn lại"),
        ("biz_111", "chi_tiet_don", "T.Tiền"),
        ("biz_127", "san_pham", "Giá niêm yết"),
        ("biz_127", "thanh_toan", "Giá trị"),
        ("biz_129", "don_hang", "Dư nợ"),
        ("biz_129", "don_hang", "Phải thu"),
        ("biz_129", "chi_tiet_don", "Tiền bán"),
    ]
    assert all(is_money_column(*example) for example in examples)
    assert is_money_column("arbitrary_shop", "chi_tiet_don", "CK")
    assert is_money_column("arbitrary_shop", "BanHang", "TT")
    assert is_money_column("arbitrary_shop", "SoNo", "Nợ")
    assert not is_money_column("biz_new", "san_pham", "Còn lại")
    assert not is_money_column("biz_new", "san_pham", "Giá trị")


def test_compiler_cache_changes_with_split_calendar(tmp_path) -> None:
    split = tmp_path / "new_split"
    business = split / "data" / "arbitrary_shop"
    business.mkdir(parents=True)
    (business / "sales.csv").write_text("Mã đơn,Tiền\nA,100\n", encoding="utf-8")
    (business / "README.md").write_text("Dữ liệu bán hàng", encoding="utf-8")
    (split / "rulebook.md").write_text("Tháng tính theo lịch", encoding="utf-8")
    calendar = split / "calendar.csv"
    calendar.write_text("date,name\n2026-01-01,A\n", encoding="utf-8")

    first = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")
    calendar.write_text("date,name\n2026-01-01,B\n", encoding="utf-8")
    second = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")

    assert first["schema_stamp"] != second["schema_stamp"]


def test_common_cache_ignores_legacy_export_version(tmp_path, monkeypatch) -> None:
    import src.data.common_normalizer as common_normalizer
    import src.data.schema_normalizer as schema_normalizer

    split = tmp_path / "new_split"
    business = split / "data" / "arbitrary_shop"
    business.mkdir(parents=True)
    (business / "sales.csv").write_text("Mã đơn,Tiền\nA,100\n", encoding="utf-8")
    (split / "rulebook.md").write_text("Tháng tính theo lịch", encoding="utf-8")

    first = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")
    bundle = first["bundle_pkl"]
    first_mtime = Path(bundle).stat().st_mtime_ns
    monkeypatch.setattr(schema_normalizer, "NORMALIZER_VERSION", schema_normalizer.NORMALIZER_VERSION + 1)
    unchanged = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")
    assert unchanged["schema_stamp"] == first["schema_stamp"]
    assert Path(bundle).stat().st_mtime_ns == first_mtime

    monkeypatch.setattr(common_normalizer, "COMMON_VERSION", common_normalizer.COMMON_VERSION + 1)
    changed = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")
    assert changed["schema_stamp"] != first["schema_stamp"]


def test_compiler_combines_only_tables_from_same_source_family(tmp_path) -> None:
    split = tmp_path / "new_split"
    business = split / "data" / "arbitrary_shop"
    business.mkdir(parents=True)
    (business / "sales_1.csv").write_text("Mã,Tiền,Qty\nS1,100,2\n", encoding="utf-8")
    (business / "sales_2.csv").write_text("Qty,Ghi chú,Tiền,Mã\n3,,200,S2\n", encoding="utf-8")
    (business / "sales_3.csv").write_text("Mã,Tiền,Qty,Ghi chú\nS3,300,4,priority\n", encoding="utf-8")
    (business / "refunds.csv").write_text("Mã,Tiền\nR1,50\n", encoding="utf-8")
    (split / "rulebook.md").write_text("Quy tắc riêng", encoding="utf-8")

    meta = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")

    assert meta["combined_keys"] == ["sales__ALL"]
    assert meta["schema_manifest"]["combined_tables"]["sales__ALL"]["grouping_evidence"] == (
        "period_or_part_fragment_with_matching_populated_source_columns"
    )
    assert "sales_3" in meta["table_keys"]
    with open(meta["bundle_pkl"], "rb") as stream:
        combined = pickle.load(stream)["combined_tables"]["sales__ALL"]
    assert combined["Mã"].tolist() == ["S1", "S2"]
    assert combined["Ghi chú"].isna().all()
    assert "refunds" in meta["table_keys"]
    assert "TABLES['refunds']" in meta["columns_directory"]
    mapping = execute_tool(BusinessStore(meta), {"tool": "column_mapping", "args": {"table": "sales__ALL"}})
    assert set(mapping["value"]) == {"sales_1", "sales_2"}
    total = execute_tool(BusinessStore(meta), {"tool": "aggregate", "args": {
        "tables": ["sales__ALL"], "metric": {"op": "sum", "column": "so_luong", "number_kind": "qty"},
    }})
    assert total["value"] == 5


def test_compiler_groups_period_sheets_but_keeps_returns_separate(tmp_path) -> None:
    split = tmp_path / "new_split"
    business = split / "data" / "arbitrary_shop"
    business.mkdir(parents=True)
    workbook = openpyxl.Workbook()
    workbook.remove(workbook.active)
    for sheet_name, order in (("T01_2026", "A"), ("T02_2026", "B"), ("Returns", "R")):
        sheet = workbook.create_sheet(sheet_name)
        sheet.append(["Mã", "Tiền"])
        sheet.append([order, 100])
    workbook.save(business / "orders.xlsx")

    meta = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")

    assert meta["combined_keys"] == ["orders__ALL"]
    assert meta["schema_manifest"]["combined_tables"]["orders__ALL"]["source_tables"] == [
        "orders__T01_2026", "orders__T02_2026",
    ]
    assert "TABLES['orders__Returns']" in meta["columns_directory"]


def test_period_sheet_order_does_not_change_combined_totals(tmp_path) -> None:
    split = tmp_path / "new_split"
    for shop, months in (("first", (1, 2)), ("reordered", (2, 1))):
        business = split / "data" / shop
        business.mkdir(parents=True)
        workbook = openpyxl.Workbook()
        workbook.remove(workbook.active)
        for month in months:
            sheet = workbook.create_sheet(f"T{month:02d}_2026")
            if month == 1:
                sheet.append(["Mã", "Tiền"])
                sheet.append(["A", 100])
            else:
                sheet.append(["Tiền", "Mã"])
                sheet.append([200, "B"])
        workbook.save(business / "orders.xlsx")

    totals = []
    for shop in ("first", "reordered"):
        meta = compile_business_bundle(split, shop, tmp_path / "cache")
        assert meta["combined_keys"] == ["orders__ALL"]
        result = execute_tool(BusinessStore(meta), {"tool": "aggregate", "args": {
            "tables": ["orders__ALL"],
            "metric": {"op": "sum", "column": "Tiền", "number_kind": "money"},
        }})
        totals.append(result["value"])
    assert totals == [300, 300]


def test_split_fragments_and_money_spellings_preserve_query_result(tmp_path) -> None:
    split = tmp_path / "private_test"
    single = split / "data" / "single_shop"
    fragmented = split / "data" / "fragmented_shop"
    single.mkdir(parents=True)
    fragmented.mkdir(parents=True)
    (single / "sales.csv").write_text(
        "Mã,Tổng tiền\nA,50k\nB,100.000đ\n", encoding="utf-8",
    )
    (fragmented / "sales_1.csv").write_text("Mã,Tổng tiền\nA,50000\n", encoding="utf-8")
    (fragmented / "sales_2.csv").write_text('Mã,Tổng tiền\nB,"100,000"\n', encoding="utf-8")

    outputs = []
    for shop, table in (("single_shop", "sales"), ("fragmented_shop", "sales__ALL")):
        meta = compile_business_bundle(split, shop, tmp_path / "cache")
        store = BusinessStore(meta)
        total = execute_tool(store, {"tool": "aggregate", "args": {
            "tables": [table], "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money"},
        }})
        mapping = execute_tool(store, {"tool": "column_mapping", "args": {"table": table}})
        rows = store.read_table(table)
        outputs.append((total["value"], len(rows), sorted(rows["Tổng tiền"].tolist()), set(mapping["value"])))
    assert outputs[0][:3] == outputs[1][:3] == (150000, 2, [50000, 100000])
    assert outputs[0][3] == {"sales"}
    assert outputs[1][3] == {"sales_1", "sales_2"}


def test_compiler_keeps_sources_with_colliding_table_names(tmp_path) -> None:
    split = tmp_path / "new_split"
    business = split / "data" / "arbitrary_shop"
    business.mkdir(parents=True)
    (business / "sales.csv").write_text("Mã,Tiền\nA,100\n", encoding="utf-8")
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.append(["Mã", "Tiền"])
    sheet.append(["B", 200])
    workbook.save(business / "sales.xlsx")

    meta = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")
    with open(meta["bundle_pkl"], "rb") as stream:
        bundle = pickle.load(stream)

    assert len(meta["table_keys"]) == 2
    assert meta["combined_keys"] == []
    assert {frame["__source_file__"].iloc[0] for frame in bundle["tables"].values()} == {
        "sales.csv", "sales.xlsx"
    }


def test_common_pipeline_does_not_use_shop_directory_name(tmp_path) -> None:
    split = tmp_path / "unseen_split"
    for shop in ("shop_a", "renamed_shop"):
        business = split / "data" / shop
        business.mkdir(parents=True)
        (business / "BanHang.csv").write_text("Mã,ĐG,TT\nA,50k,100k\n", encoding="utf-8")

    first = compile_business_bundle(split, "shop_a", tmp_path / "cache")
    second = compile_business_bundle(split, "renamed_shop", tmp_path / "cache")

    assert first["schema_manifest"] == second["schema_manifest"]
    with open(first["bundle_pkl"], "rb") as stream:
        original = pickle.load(stream)["tables"]["BanHang"]
    with open(second["bundle_pkl"], "rb") as stream:
        renamed = pickle.load(stream)["tables"]["BanHang"]
    pd.testing.assert_frame_equal(original, renamed)


def test_public_inference_uses_common_pipeline_independent_of_shop_id(tmp_path) -> None:
    split = tmp_path / "public_test"
    for shop in ("dev_001", "unseen_shop"):
        business = split / "data" / shop
        business.mkdir(parents=True)
        (business / "BanHang.csv").write_text("Mã,Tổng tiền,Số lượng\n001,50k,2 cái\n", encoding="utf-8")

    first = compile_business_bundle(split, "dev_001", tmp_path / "cache")
    second = compile_business_bundle(split, "unseen_shop", tmp_path / "cache")

    assert first["schema_manifest"] == second["schema_manifest"]
    assert first["schema_manifest"]["pipeline"] == "common"
    assert first["normalized_sqlite"] is None
    with open(first["bundle_pkl"], "rb") as stream:
        original = pickle.load(stream)["tables"]["BanHang"]
    with open(second["bundle_pkl"], "rb") as stream:
        renamed = pickle.load(stream)["tables"]["BanHang"]
    pd.testing.assert_frame_equal(original, renamed)
    assert original["Tổng tiền"].iloc[0] == 50_000
    assert original["Số lượng"].iloc[0] == 2
    store = BusinessStore(first)
    catalog = execute_tool(store, {"tool": "catalog", "args": {"tables": ["BanHang"]}})["value"]
    mapping = execute_tool(store, {"tool": "column_mapping", "args": {"table": "BanHang"}})["value"]
    assert catalog["BanHang"]["quantity_review"]["Số lượng"]["status"] == "parsed"
    assert mapping["BanHang"]["quantity_review"]["Số lượng"]["parse_rate"] == 1.0


def test_source_mapping_tool_uses_loader_provenance(tmp_path) -> None:
    split = tmp_path / "new_split"
    business = split / "data" / "arbitrary_shop"
    business.mkdir(parents=True)
    (business / "sales.csv").write_text("Mã,Mã,Tổng tiền,Ghi chú\nA,B,50k,\nC,D,1.000,\n", encoding="utf-8")

    meta = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")
    store = BusinessStore(meta)
    catalog = execute_tool(store, {"tool": "catalog", "args": {"tables": ["sales"]}})["value"]
    mapping = execute_tool(store, {"tool": "column_mapping", "args": {"table": "sales"}})["value"]["sales"]

    assert catalog["sales"]["empty_columns"] == ["Ghi chú"]
    assert catalog["sales"]["money_columns"] == ["Tổng tiền"]
    assert catalog["sales"]["ambiguous_money"]["Tổng tiền"] == {
        "total": 1, "reason": "single_separator_three_digits",
    }
    assert mapping["ambiguous_money"]["Tổng tiền"]["examples"] == {"1.000": 1}
    assert mapping["columns"][1]["column"] == "Mã_1"
    assert mapping["columns"][1]["source_header"] == "Mã"
    assert mapping["columns"][1]["source_position"] == 2
    assert mapping["columns"][2]["transform"] == "parse_money"
    assert mapping["columns"][3]["status"] == "empty_source"
    unavailable = execute_tool(store, {"tool": "aggregate", "args": {
        "tables": ["sales"], "metric": {"op": "sum", "column": "Ghi chú", "number_kind": "money"},
    }})
    assert unavailable["suggested_type"] == "unanswerable"
    assert unavailable["value"] is None


def test_common_catalog_exposes_verified_order_key_evidence(tmp_path) -> None:
    split = tmp_path / "new_split"
    business = split / "data" / "arbitrary_shop"
    business.mkdir(parents=True)
    (business / "orders.csv").write_text("MaHoaDon,Tiền\nA1,100\nA2,200\n", encoding="utf-8")
    (business / "lines.csv").write_text("Mã đơn,SL\nA1,1\nA1,2\nA2,1\n", encoding="utf-8")

    meta = compile_business_bundle(split, "arbitrary_shop", tmp_path / "cache")
    result = execute_tool(BusinessStore(meta), {"tool": "catalog", "args": {"tables": ["lines"]}})
    relation = result["value"]["lines"]["relationship_candidates"][0]

    assert relation["right_table"] == "orders"
    assert relation["status"] == "many_to_one_candidate"
    assert relation["matched_non_null_rows"] == 3
    assert relation["match_rate"] == 1.0
