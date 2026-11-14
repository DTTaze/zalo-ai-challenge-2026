"""Dynamic Few-Shot Router for DataMate Tool Agent.

Uses BM25 token matching over a curated bank of canonical business query-tool pairs
to provide high-relevance in-context exemplars for the SLM.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

# Curated canonical exemplars mapping Vietnamese business intents to gold tool calls
_EXEMPLAR_BANK: list[dict[str, Any]] = [
    {
        "id": "best_seller_qty",
        "query": "Mặt hàng bán chạy nhất tháng 6 năm 2026 là gì / top 5 món bán chạy nhất",
        "keywords": ["bán chạy nhất", "bán nhiều nhất", "top hàng bán chạy", "món bán chạy", "sp bán chạy"],
        "exemplar": {
            "mode": "tool",
            "tool": "revenue_clean",
            "args": {
                "tables": ["<tên_bảng_bán_hàng>"],
                "order_id_col": "<cột_mã_đơn>",
                "date_col": "<cột_ngày>",
                "status_col": "<cột_trạng_thái>",
                "period": {"column": "<cột_ngày>", "from": "YYYY-MM-DD", "to": "YYYY-MM-DD"},
                "mode": "rank",
                "entity_col": "<cột_tên_hàng>",
                "entity_type": "item",
                "metric": {"op": "sum", "column": "<cột_số_lượng_đơn_vị_cơ_bản>", "number_kind": "qty"},
                "k": 1,
                "sort": "desc"
            }
        },
        "note": "Rulebook §3: xếp theo lượng đã quy về đơn vị cơ bản trên đơn hợp lệ. Nếu chỉ có lượng thô, dùng metric.unit_conversion từ bảng quy đổi hoặc README; tool loại cả đơn huỷ và trả."
    },
    {
        "id": "revenue_period",
        "query": "Tổng doanh thu tháng 6 năm 2026 là bao nhiêu / Doanh thu bán hàng",
        "keywords": ["tổng doanh thu", "doanh thu tháng", "bán được bao nhiêu tiền", "thu về bao nhiêu tiền"],
        "exemplar": {
            "mode": "tool",
            "tool": "revenue_clean",
            "args": {
                "tables": ["<tên_bảng_bán_hàng>"],
                "order_id_col": "<cột_mã_đơn>",
                "date_col": "<cột_ngày>",
                "amount_col": "<cột_thành_tiền>",
                "status_col": "<cột_trạng_thái>",
                "period": {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD"},
                "mode": "revenue"
            }
        },
        "note": "Dùng revenue_clean tự động trừ đơn hủy, trừ toàn bộ đơn trả hàng (§1) và loại subtotal (§8)."
    },
    {
        "id": "compare_percent",
        "query": "Doanh thu tháng 3/2026 so với tháng 3/2025 tăng hay giảm bao nhiêu %",
        "keywords": ["so với cùng kỳ", "so với tháng trước", "tăng hay giảm bao nhiêu %", "thay đổi bao nhiêu %"],
        "exemplar": {
            "mode": "tool",
            "tool": "revenue_clean",
            "args": {
                "tables": ["<tên_bảng_bán_hàng>"],
                "order_id_col": "<cột_mã_đơn>",
                "date_col": "<cột_ngày>",
                "amount_col": "<cột_thành_tiền>",
                "status_col": "<cột_trạng_thái>",
                "mode": "compare_percent",
                "variants": [
                    {"period": {"from": "2026-03-01", "to": "2026-03-31"}},
                    {"period": {"from": "2025-03-01", "to": "2025-03-31"}}
                ]
            }
        },
        "note": "So sánh % kỳ này so với kỳ trước: variant 1 là kỳ hiện tại, variant 2 là kỳ gốc đối chiếu."
    },
    {
        "id": "cancel_rate",
        "query": "Trong tháng 3/2026, tỉ lệ đơn huỷ là bao nhiêu phần trăm",
        "keywords": ["tỉ lệ đơn huỷ", "tỉ lệ hủy đơn", "tỉ lệ bị hủy", "phần trăm đơn hủy"],
        "exemplar": {
            "mode": "tool",
            "tool": "revenue_clean",
            "args": {
                "tables": ["<tên_bảng_bán_hàng>"],
                "order_id_col": "<cột_mã_đơn>",
                "date_col": "<cột_ngày>",
                "amount_col": "<cột_thành_tiền>",
                "status_col": "<cột_trạng_thái>",
                "period": {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD"},
                "mode": "cancel_rate"
            }
        },
        "note": "mode='cancel_rate' tự tính chuẩn tỉ lệ đơn hủy theo công thức Rulebook."
    },
    {
        "id": "debt_top_k",
        "query": "Tính đến hết ngày 27/10/2025, 3 khách nào đang nợ nhiều nhất, mỗi người còn nợ bao nhiêu",
        "keywords": ["nợ nhiều nhất", "top khách nợ", "khách đang nợ", "dư nợ lớn nhất"],
        "exemplar": {
            "mode": "tool",
            "tool": "debt_flow",
            "args": {
                "order_table": "<bảng_đơn_hàng>",
                "payment_table": "<bảng_sổ_quỹ>",
                "order_id_col": "<cột_mã_đơn>",
                "order_total_col": "<cột_tổng_tiền>",
                "payment_order_id_col": "<cột_mã_đơn_bảng_quỹ>",
                "payment_amount_col": "<cột_tiền_thu>",
                "order_date_col": "<cột_ngày_đơn>",
                "payment_date_col": "<cột_ngày_thu>",
                "customer_col": "<cột_tên_khách_hàng>",
                "cutoff_date": "YYYY-MM-DD",
                "k": 3,
                "mode": "outstanding_top_k",
                "output_format": "table",
                "table_columns": ["khach_hang", "so_tien_no"]
            }
        },
        "note": "Cột đối tượng đầu tiên LUÔN LẤY TÊN KHÁCH HÀNG (từ cột Tên/Đối tác/Bên mua), không chỉ để mã."
    },
    {
        "id": "shift_order_count_percent",
        "query": "Tuần trước số đơn ca chiều chênh ca sáng bao nhiêu phần trăm",
        "keywords": ["số đơn ca chiều", "chênh ca sáng", "ca chiều so với ca sáng", "phần trăm giữa hai ca"],
        "exemplar": {
            "mode": "tool",
            "tool": "revenue_clean",
            "args": {
                "tables": ["<bảng_hóa_đơn>"],
                "order_id_col": "<cột_mã_đơn>",
                "date_col": "<cột_ngày>",
                "status_col": "<cột_trạng_thái>",
                "period": {"kind": "last_week", "as_of_date": "YYYY-MM-DD"},
                "metric_mode": "order_count",
                "variants": [
                    {"shift": {"column": "<cột_thời_gian_tạo>", "kind": "afternoon"}},
                    {"shift": {"column": "<cột_thời_gian_tạo>", "kind": "morning"}},
                ],
                "mode": "compare_percent",
            },
        },
        "note": "So sánh số đơn theo ca dùng shift, không lọc ca bằng cột kênh bán. Variant 1 là ca chiều, variant 2 là ca sáng.",
    },
    {
        "id": "debtor_count",
        "query": "Đến hết ngày 14/06/2025, có bao nhiêu khách còn nợ cửa hàng / số khách còn công nợ",
        "keywords": ["bao nhiêu khách còn nợ", "số khách còn công nợ", "số khách nợ"],
        "exemplar": {
            "mode": "tool",
            "tool": "debt_flow",
            "args": {
                "order_table": "<bảng_đơn_hàng>",
                "payment_table": "<bảng_sổ_quỹ>",
                "cutoff_date": "YYYY-MM-DD",
                "mode": "debtor_count"
            }
        },
        "note": "mode='debtor_count' đếm số khách hàng có số dư nợ lũy kế > 0 tính đến cutoff_date."
    },
    {
        "id": "debt_both",
        "query": "Tháng 6/2026 khách Tô Phúc Huy ghi nợ thêm bao nhiêu và trả nợ được bao nhiêu",
        "keywords": ["ghi nợ thêm", "trả nợ được", "nợ thêm, trả được", "nợ thêm bao nhiêu"],
        "exemplar": {
            "mode": "tool",
            "tool": "debt_flow",
            "args": {
                "order_table": "<bảng_đơn_hàng>",
                "payment_table": "<bảng_sổ_quỹ>",
                "customer_filter": "Tên khách hàng",
                "period": {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD"},
                "mode": "both"
            }
        },
        "note": "mode='both' trả về mảng đúng 2 số theo thứ tự: [nợ_thêm, trả_được]."
    },
    {
        "id": "peak_day",
        "query": "Tháng 3/2025 ngày nào cửa hàng bán được nhiều tiền nhất / ngày doanh thu cao nhất",
        "keywords": ["ngày nào bán được nhiều tiền nhất", "ngày doanh thu cao nhất", "revenue ngày nào cao nhất", "ngày nào cao nhất"],
        "exemplar": {
            "mode": "tool",
            "tool": "revenue_clean",
            "args": {
                "tables": ["<tên_bảng_bán_hàng>"],
                "order_id_col": "<cột_mã_đơn>",
                "date_col": "<cột_ngày>",
                "amount_col": "<cột_thành_tiền>",
                "status_col": "<cột_trạng_thái>",
                "period": {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD"},
                "mode": "peak_day",
                "output_format": "date"
            }
        },
        "note": "mode='peak_day' tự động nhóm theo ngày và trả về ngày YYYY-MM-DD có doanh số cao nhất."
    },
    {
        "id": "avg_order_value",
        "query": "Doanh thu bình quân mỗi bill là bao nhiêu / giá trị trung bình một đơn",
        "keywords": ["bình quân mỗi bill", "giá trị trung bình một đơn", "bình quân mỗi đơn", "trung bình 1 bill"],
        "exemplar": {
            "mode": "tool",
            "tool": "revenue_clean",
            "args": {
                "tables": ["<tên_bảng_bán_hàng>"],
                "order_id_col": "<cột_mã_đơn>",
                "date_col": "<cột_ngày>",
                "amount_col": "<cột_thành_tiền>",
                "status_col": "<cột_trạng_thái>",
                "period": {"from": "YYYY-MM-DD", "to": "YYYY-MM-DD"},
                "mode": "avg_order_value"
            }
        },
        "note": "mode='avg_order_value' tính tổng doanh thu hợp lệ chia cho tổng số đơn hợp lệ trong kỳ."
    },
    {
        "id": "avg_unit_cost",
        "query": "Nhập bánh croissant bình quân bao nhiêu tiền một hộp / giá nhập bình quân",
        "keywords": ["bình quân bao nhiêu tiền một", "giá nhập bình quân", "bình quân bn tiền một hộp", "bình quân 1 hộp"],
        "exemplar": {
            "mode": "tool",
            "tool": "aggregate",
            "args": {
                "tables": ["<bảng_chi_tiết_nhập>"],
                "join": [
                    {"table": "<bảng_phiếu_nhập>", "left_on": ["<mã_cửa_hàng>", "<mã_phiếu_nhập>"], "right_on": ["<mã_cửa_hàng>", "<mã_phiếu_nhập>"], "columns": ["<cột_ngày>", "<cột_trạng_thái>"]},
                    {"table": "<bảng_sản_phẩm>", "left_on": ["<mã_cửa_hàng>", "<mã_hàng>"], "right_on": ["<mã_cửa_hàng>", "<mã_hàng>"], "columns": ["<cột_tên_hàng>"]},
                ],
                "filters": [
                    {"column": "dim__<cột_tên_hàng>", "op": "contains", "value": "tên sản phẩm"},
                    {"column": "dim__<cột_trạng_thái>", "op": "not_contains", "value": "huỷ"},
                ],
                "period": {"column": "dim__<cột_ngày>", "from": "YYYY-MM-DD", "to": "YYYY-MM-DD"},
                "metric": {"op": "weighted_avg", "columns": ["<cột_đơn_giá>", "<cột_số_lượng_nhập>"], "number_kind": "money", "second_number_kind": "qty", "round_decimals": 0}
            }
        },
        "note": "Giá nhập bình quân = tổng (đơn giá × số lượng nhập) chia tổng số lượng nhập; bỏ phiếu huỷ theo rulebook."
    },
    {
        "id": "item_quantity_period",
        "query": "Tháng 9 bán ra bao nhiêu đĩa món Sò huyết xào me",
        "keywords": ["bán ra bao nhiêu", "bao nhiêu đĩa", "bao nhiêu sản phẩm", "số lượng bán ra"],
        "exemplar": {
            "mode": "tool",
            "tool": "aggregate",
            "args": {
                "tables": ["<bảng_chi_tiết_hóa_đơn>"],
                "prep": {"dedupe_exact": True},
                "join": {"table": "<bảng_hóa_đơn>", "left_on": "<cột_mã_đơn>", "right_on": "<cột_mã_đơn>", "columns": ["<cột_ngày>", "<cột_trạng_thái>"]},
                "filters": [
                    {"column": "<cột_tên_hàng>", "op": "eq", "value": "tên món"},
                    {"column": "dim__<cột_trạng_thái>", "op": "not_contains", "value": "huỷ"},
                ],
                "period": {"column": "dim__<cột_ngày>", "from": "YYYY-MM-DD", "to": "YYYY-MM-DD"},
                "metric": {"op": "sum", "column": "<cột_số_lượng>", "number_kind": "qty", "round_decimals": 0},
            },
        },
        "note": "Chi tiết hóa đơn không có ngày/trạng thái thì join header theo mã đơn; dedupe_exact loại dòng xuất trùng và lọc đơn huỷ.",
    },
    {
        "id": "installment_debt_snapshot",
        "query": "Đến ngày hỏi, các hợp đồng trả góp còn nợ bao nhiêu và có mấy kỳ quá hạn?",
        "keywords": ["kỳ góp quá hạn", "hợp đồng trả góp còn nợ", "sổ góp", "tiền góp quá hạn"],
        "exemplar": {
            "mode": "tool",
            "tool": "phone_debt_as_of",
            "args": {
                "as_of_date": "YYYY-MM-DD",
                "contracts_table": "<bảng_sổ_góp>",
                "order_id_col": "<cột_mã_hợp_đồng>",
                "purchase_date_col": "<cột_ngày_mua>",
                "total_col": "<cột_giá>",
                "down_payment_col": "<cột_trả_trước>",
                "payment_date_col": "<cột_ngày_góp>",
                "payment_amount_col": "<cột_đã_góp>",
                "installment_count_col": "<cột_số_kỳ>",
                "installment_amount_col": "<cột_góp_mỗi_kỳ>",
                "due_day_col": "<cột_ngày_hạn_góp>"
            }
        },
        "note": "Đường bundle chung nhận tên bảng/cột nguồn; khoản trả cùng ngày mua đã nằm trong nợ lúc mua. Chỉ trừ khoản trả sau ngày mua đến mốc hỏi."
    },
    {
        "id": "order_count_temporal",
        "query": "Cho tôi biết số đơn hôm qua / hôm nay cửa hàng có bao nhiêu đơn",
        "keywords": ["số đơn hôm qua", "số đơn hôm nay", "hôm nay có bao nhiêu đơn", "hôm qua bán được mấy đơn"],
        "exemplar": {
            "mode": "tool",
            "tool": "revenue_clean",
            "args": {
                "tables": ["<tên_bảng_bán_hàng>"],
                "order_id_col": "<cột_mã_đơn>",
                "date_col": "<cột_ngày>",
                "amount_col": "<cột_thành_tiền>",
                "status_col": "<cột_trạng_thái>",
                "period": {"kind": "today"},
                "mode": "order_count"
            }
        },
        "note": "Đếm số đơn dùng mode='order_count', kỳ 'today' hoặc 'yesterday' kết hợp as_of_date."
    }
]


def _tokenize(text: str) -> list[str]:
    return [w.lower() for w in re.findall(r"[\w/]+", text) if len(w) > 1]


class FewShotRouter:
    """Retrieves top-k relevant canonical tool exemplars for a given question using BM25 scoring."""

    def __init__(self, exemplars: list[dict[str, Any]] | None = None) -> None:
        self.bank = exemplars or _EXEMPLAR_BANK
        self._doc_lens = [len(_tokenize(item["query"] + " " + " ".join(item.get("keywords", [])))) for item in self.bank]
        self._avg_dl = sum(self._doc_lens) / max(len(self._doc_lens), 1)

        # Precompute inverted index and document frequencies
        self._dfs: Counter[str] = Counter()
        self._doc_tfs: list[Counter[str]] = []
        for item in self.bank:
            tokens = _tokenize(item["query"] + " " + " ".join(item.get("keywords", [])))
            tf = Counter(tokens)
            self._doc_tfs.append(tf)
            for token in tf.keys():
                self._dfs[token] += 1

    def retrieve(self, query: str, top_k: int = 2) -> list[dict[str, Any]]:
        """Return the top_k most relevant exemplars for the input query."""
        q_tokens = _tokenize(query)
        if not q_tokens:
            return self.bank[:top_k]

        n_docs = len(self.bank)
        k1 = 1.5
        b = 0.75
        scores: list[tuple[float, int]] = []

        q_lower = query.lower()

        for idx, item in enumerate(self.bank):
            score = 0.0
            doc_len = self._doc_lens[idx]
            tf_map = self._doc_tfs[idx]

            # Direct keyword match boost
            for kw in item.get("keywords", []):
                if kw.lower() in q_lower:
                    score += 5.0

            # BM25 token matching
            for token in q_tokens:
                if token not in tf_map:
                    continue
                df = self._dfs[token]
                idf = math.log((n_docs - df + 0.5) / (df + 0.5) + 1.0)
                tf = tf_map[token]
                denom = tf + k1 * (1.0 - b + b * (doc_len / self._avg_dl))
                score += idf * ((tf * (k1 + 1.0)) / denom)

            scores.append((score, idx))

        scores.sort(key=lambda x: x[0], reverse=True)
        return [self.bank[idx] for score, idx in scores[:top_k] if score > 0.5]

    def render_prompt_section(self, query: str, top_k: int = 2) -> str:
        """Format the retrieved exemplars into a concise Markdown prompt section."""
        matches = self.retrieve(query, top_k=top_k)
        if not matches:
            return ""

        parts = ["## VÍ DỤ THAM KHẢO TƯƠNG TỰ (FEW-SHOT EXAMPLES)"]
        for i, m in enumerate(matches, 1):
            ex_json = str(m["exemplar"]).replace("'", '"')
            parts.append(f"Ví dụ {i}:")
            parts.append(f"- Ý định câu hỏi: \"{m['query']}\"")
            parts.append(f"- Kế hoạch Tool chuẩn:\n{ex_json}")
            if m.get("note"):
                parts.append(f"- 💡 Lưu ý: {m['note']}")
        return "\n".join(parts)

