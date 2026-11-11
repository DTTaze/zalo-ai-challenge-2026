"""Calculate point-in-time debt from normalized payment events."""

from __future__ import annotations

from datetime import date
from typing import Callable

import pandas as pd


def phone_debt_as_of(
    read_table: Callable[[str], pd.DataFrame], as_of_date: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return positive order balances and all installment periods at the cutoff."""
    cutoff = date.fromisoformat(as_of_date).isoformat()
    balances = []
    paid_installments = None
    for contracts, payments in (("SoNo", "TraNo"), ("SoGop", "TraGop")):
        orders = read_table(contracts)
        order_date = orders["Ngày mua chuẩn"].astype("string")
        eligible = orders.loc[
            order_date.le(cutoff) & orders["Được tính công nợ"].eq(1) & orders["Khóa đơn"].notna(),
            ["Khóa đơn", "Khách", "Ngày mua chuẩn", "Nợ lúc mua"],
        ].copy()
        events = read_table(payments)
        paid_on = events["Ngày chuẩn"].astype("string")
        paid = events.loc[
            paid_on.le(cutoff) & events["Là trả nợ sau ngày mua"].eq(1)
        ].groupby("Khóa đơn")["Số tiền trả chuẩn"].sum()
        eligible["Tiền còn nợ"] = eligible["Nợ lúc mua"] - eligible["Khóa đơn"].map(paid).fillna(0)
        balances.append(eligible)
        if contracts == "SoGop":
            paid_installments = paid.reindex(eligible["Khóa đơn"]).fillna(0)

    outstanding = pd.concat(balances, ignore_index=True)
    if outstanding["Khóa đơn"].duplicated().any():
        raise ValueError("An order appears in multiple debt contracts")
    outstanding = outstanding.loc[outstanding["Tiền còn nợ"].gt(0)]
    schedule = read_table("LichGop").sort_values(["Khóa đơn", "Số thứ tự kỳ"]).copy()
    schedule = schedule.loc[schedule["Khóa đơn"].isin(paid_installments.index)].copy()
    amount = schedule["Tiền đến hạn"]
    previous = schedule.groupby("Khóa đơn")["Tiền đến hạn"].cumsum() - amount
    paid_per_period = (schedule["Khóa đơn"].map(paid_installments) - previous).clip(lower=0)
    schedule["Tiền kỳ còn thiếu"] = (amount - paid_per_period).clip(lower=0)
    schedule["Quá hạn"] = schedule["Ngày đến hạn"].lt(cutoff) & schedule["Tiền kỳ còn thiếu"].gt(0)
    return outstanding, schedule


def lot_inventory_as_of(
    read_table: Callable[[str], pd.DataFrame], as_of_date: str, *, pos: bool,
) -> pd.DataFrame:
    """Compute lot balances from dated movements, preserving unknown return dates."""
    cutoff = date.fromisoformat(as_of_date).isoformat()
    lots = read_table("LoHang_ChiTiet")
    lot_code = "MaLo" if pos else "Mã lô"
    received_on = "Ngày chuẩn" if "Ngày chuẩn" in lots else "Ngày nhập chuẩn"
    lots = lots.loc[lots[received_on].astype("string").le(cutoff)].copy()
    moves = read_table("chi_tiet_don_lo" if pos else "DonHang_Lo")
    moves = moves.loc[moves["Trạng thái chuẩn"].ne("huỷ")].copy()
    ordered = moves["Ngày đặt đơn"].astype("string")
    sold = ("Số lượng quy đổi" if "Số lượng quy đổi" in moves else "SLQuyDoi") if pos else "Số lượng"
    returned = "SLTraQuyDoi" if pos else "Số lượng trả"

    def movement_total(frame: pd.DataFrame, amount: str) -> pd.Series:
        numeric = pd.to_numeric(frame[amount], errors="coerce")
        return numeric.groupby(frame[lot_code]).sum(min_count=1)

    sold_by_lot = movement_total(moves.loc[ordered.le(cutoff)], sold)
    returns = moves.loc[pd.to_numeric(moves[returned], errors="coerce").gt(0)]
    if pos:
        events = read_table("tra_hang")
        dates = events[["MaHoaDon", "Ngày chuẩn"]].dropna().drop_duplicates()
        unique_dates = dates.loc[~dates["MaHoaDon"].duplicated(keep=False)].set_index("MaHoaDon")["Ngày chuẩn"]
        returned_on = returns["Khóa đơn"].map(unique_dates).astype("string")
    else:
        # The lot movement records contain a returned quantity but no return
        # event date. Do not assign that movement to an invented calendar day.
        returned_on = pd.Series(pd.NA, index=returns.index, dtype="string")
    returned_by_lot = movement_total(returns.loc[returned_on.le(cutoff)], returned)
    unknown_returns = returns.loc[returned_on.isna() & returns["Ngày đặt đơn"].astype("string").le(cutoff), lot_code]
    balance = lots["Số lượng nhập quy đổi"] - lots[lot_code].map(sold_by_lot).fillna(0)
    balance += lots[lot_code].map(returned_by_lot).fillna(0)
    lots["Số lượng tồn quy đổi"] = balance.mask(lots[lot_code].isin(unknown_returns))
    lots["Tiền vốn lô tồn"] = lots["Số lượng tồn quy đổi"] * lots.get("Giá nhập đơn vị cơ bản", pd.NA)
    return lots
