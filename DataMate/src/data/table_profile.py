"""Evidence-only table profiles for unknown business schemas."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

import pandas as pd


_ORDER_KEYS = {
    "madonhang", "madon", "mahoadon", "sohoadon", "sohd", "bill", "hd",
    "soct", "machungtu", "iddonhang", "orderid", "madonban",
}
_KEY_FAMILIES = {
    "order_id": _ORDER_KEYS,
    "customer_id": {
        "makhachhang", "makhach", "makh", "sokh", "customerid", "idkhachhang",
        "makhachmua", "makhachlesi",
    },
    "product_id": {"mahanghoa", "mahang", "masanpham", "masp", "idsp", "sku", "barcode", "mabarcode"},
}
_ROLE_TOKENS = {
    "sales": ("banhang", "sales", "chitietdon", "chitiethoadon"),
    "payment": ("thanhtoan", "phieuthu", "trano"),
    "product": ("sanpham", "danhmuc", "hanghoa"),
    "inventory": ("tonkho", "thekho", "lohang"),
}


def _fold(value: str) -> str:
    nfd = unicodedata.normalize("NFD", value.casefold()).replace("đ", "d")
    return re.sub(r"[^a-z0-9]", "", "".join(char for char in nfd if unicodedata.category(char) != "Mn"))


def profile_table(table: str, frame: pd.DataFrame) -> dict[str, Any]:
    """Report possible roles/keys without creating joins or dropping any rows."""
    real_columns = [column for column in frame if not column.startswith("__")]
    join_keys = []
    for column in real_columns:
        family = next((role for role, headers in _KEY_FAMILIES.items() if _fold(column) in headers), None)
        if family is None:
            continue
        observed = frame[column].dropna()
        try:
            unique = int(observed.nunique(dropna=True))
        except TypeError:
            unique = None
        join_keys.append({
            "family": family,
            "column": column, "observed_rows": int(len(observed)),
            "distinct_values": unique,
            "repeated_rows": int(len(observed) - unique) if unique is not None else None,
            "null_rows": int(len(frame) - len(observed)),
        })
    key_evidence = [{key: value for key, value in item.items() if key != "family"}
                    for item in join_keys if item["family"] == "order_id"]
    grain = "unknown"
    if len(key_evidence) == 1 and key_evidence[0]["observed_rows"] and key_evidence[0]["repeated_rows"] is not None:
        grain = "order_lines_or_events_candidate" if key_evidence[0]["repeated_rows"] else "order_header_candidate"
    elif len(key_evidence) > 1:
        grain = "ambiguous_order_keys"
    table_name = _fold(table)
    roles = [role for role, tokens in _ROLE_TOKENS.items() if any(token in table_name for token in tokens)]
    return {"grain_candidate": grain, "table_role_candidates": roles,
            "order_key_candidates": key_evidence, "join_key_candidates": join_keys}
