"""Split a documented composite cafe item into its main item and toppings."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from src.data.dm_helpers import parse_money_scalar


_TOPPING = re.compile(r"(?:(\d+)\s+)?(.+?)\s*\(([\d.,]+\s*(?:đ|₫|k|tr)?)\)", re.I)
_SIZE = re.compile(r"\s*\(([ML])\)$", re.I)


class ToppingDataError(ValueError):
    def __init__(self, reason: str, row: dict[str, Any]) -> None:
        super().__init__(reason)
        self.reason = reason
        self.row = row


def split_toppings(
    frame: pd.DataFrame, product: str, qty: str, amount: str,
) -> pd.DataFrame:
    """Preserve each source line's money while assigning topping counts and money."""
    output: list[dict[str, Any]] = []
    composite_rows = 0
    topping_rows = 0
    for source_row in frame.to_dict("records"):
        row = dict(source_row)
        name = row.get(product)
        main, *parts = str(name).split(" + ") if pd.notna(name) else ("",)
        row.update({"Tên món gốc": _SIZE.sub("", main), "Loại mục": "Món chính", "Là dòng đầu mục": 1})
        size = _SIZE.search(main)
        row["Size"] = size[1].upper() if size else None
        toppings: list[dict[str, Any]] = []
        for part in parts:
            match = _TOPPING.fullmatch(part.strip())
            if not match:
                raise ToppingDataError("unrecognized_topping", source_row)
            cost = parse_money_scalar(match[3])
            if pd.isna(cost) or cost < 0:
                raise ToppingDataError("invalid_topping_amount", source_row)
            toppings.append({**row, product: match[2].strip(), qty: int(match[1] or 1), amount: cost,
                             "Đơn vị tính": "phần", "Size": None, "Tên món gốc": match[2].strip(),
                             "Loại mục": "Topping", "Là dòng đầu mục": 0})
        if toppings:
            line_amount = parse_money_scalar(row.get(amount))
            if pd.isna(line_amount):
                raise ToppingDataError("invalid_composite_amount", source_row)
            row[product] = main
            row[amount] = line_amount - sum(t[amount] for t in toppings)
            composite_rows += 1
            topping_rows += len(toppings)
        output.extend([row, *toppings])
    result = pd.DataFrame(output, columns=list(dict.fromkeys([*frame.columns, "Tên món gốc", "Loại mục", "Là dòng đầu mục", "Size", "Đơn vị tính"])))
    result.attrs.update(frame.attrs)
    result.attrs["topping_expansion"] = {
        "composite_source_rows": composite_rows, "topping_rows": topping_rows,
    }
    return result
