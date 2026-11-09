"""Dynamic Rulebook parser & Solar-Lunar Calendar date resolver."""

from __future__ import annotations

import calendar as pycal
import csv
import datetime as dt
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


_INDUSTRY_KEYWORDS: dict[str, list[str]] = {
    "cà phê": ["quán cà phê", "cà phê", "cafe", "coffee", "trà sữa", "trà đào", "bạc xỉu", "topping", "pha chế", "size m", "size l"],
    "nhà thuốc": ["nhà thuốc", "quầy thuốc", "dược", "hoạt chất", "kê đơn", "lô hàng", "hạn dùng", "thong_tin_thuoc", "danhsachthuoc"],
    "vật liệu xây dựng": ["vật liệu xây dựng", "vlxd", "xi măng", "gạch", "cát ", "thép", "ống pvc", "tôn ", "đợt giao"],
    "mẹ và bé": ["mẹ và bé", "mẹ & bé", "bỉm", "tã", "sữa bột", "sữa công thức", "điểm tích lũy"],
    "sửa xe": ["sửa xe", "tiệm xe", "biển số", "nhớt", "vá ", "phụ tùng", "bảo dưỡng", "lượt xe", "ắc quy"],
    "cửa hàng điện thoại": ["cửa hàng điện thoại", "điện thoại", "iphone", "samsung", "oppo", "xiaomi", "imei", "trả góp", "thu máy cũ"],
}

# Specialized bullet rules (matched by prefix of "- <topic>:") pruned ONLY when question lacks their trigger keywords
_CONDITIONAL_BULLET_TRIGGERS: list[tuple[str, tuple[str, ...]]] = [
    ("- Tết năm Y", ("tết", "tet", "âm lịch", "tháng chạp", "tháng giêng", "mùng")),
    ("- Ca sáng, ca chiều", ("ca sáng", "ca chiều", "ca ", "theo ca")),
    ("- Trung bình mỗi ngày thứ", ("thứ ", "chủ nhật", "mỗi ngày")),
    ("- Tuần:", ("tuần", "thứ hai", "chủ nhật")),
    ("- Tháng này:", ("tháng này", "tháng trước", "cùng kỳ")),
    ("- Từ đầu năm", ("đầu năm", "tới nay", "đến nay")),
    ("- N ngày gần nhất", ("gần nhất", "gần đây", "vừa qua", "qua")),
    ("- Báo cáo tiền mặt theo ca", ("báo cáo ca", "theo ca", "ca ", "tiền mặt")),
    ("- Tỉ lệ đơn huỷ trong kỳ", ("tỉ lệ", "tỷ lệ", "phần trăm", "%", "huỷ", "hủy")),
    ("- Phần trăm thay đổi", ("phần trăm", "%", "tăng trưởng", "thay đổi", "so với", "tăng", "giảm")),
    ("- Chênh lệch, hơn / kém", ("chênh", "hơn", "kém", "tăng", "giảm", "so với")),
    ("- Doanh thu theo nhóm khách", ("nhóm khách", "hạng khách", "khách sỉ", "vãng lai", "tỉ trọng", "tỷ trọng")),
    ("- Doanh thu theo hình thức thanh toán", ("thanh toán", "tiền mặt", "chuyển khoản", "cod", "quẹt thẻ", "ví", "hình thức")),
    ("- Nhóm hàng:", ("nhóm", "loại", "danh mục")),
    ("- Bán chạy:", ("bán chạy", "nhiều nhất", "hot nhất", "top", "xếp hạng", "ít nhất")),
    ("- Hàng lời nhất", ("lời", "lãi", "lợi nhuận")),
    ("- Nhân viên bán giỏi nhất", ("nhân viên", "người bán", "thu ngân", "sale", "giỏi nhất")),
    ("- Khách trung thành nhất", ("trung thành", "ngày có mua", "mua nhiều ngày")),
    ("- Khách sộp nhất", ("sộp", "trung bình một đơn", "trung bình đơn", "giá trị trung bình")),
    ("- Khách hay đổi ý nhất", ("đổi ý", "huỷ", "hủy")),
    ("- Mặt hàng được ưa chuộng nhất", ("ưa chuộng", "nhiều đơn nhất", "phổ biến")),
    ("- Nhân viên, thợ chăm chỉ nhất", ("chăm chỉ", "ngày làm việc", "thợ")),
    ("- Ngày đắt khách nhất", ("đắt khách", "đông khách", "nhiều đơn nhất", "ngày nào")),
    ("- Giờ cao điểm", ("cao điểm", "khung giờ", "giờ nào", "mấy giờ")),
    ("- Tiền nhập hàng trong kỳ", ("nhập", "nhà cung cấp", "ncc")),
    ("- Nhà cung cấp chính", ("nhà cung cấp", "ncc", "nhập")),
    ("- Nhập trừ bán", ("nhập", "chênh")),
    ("- Giá nhập bình quân", ("giá nhập", "nhập bình quân", "nhập trung bình", "nhập")),
    ("- Tồn theo đơn vị lớn", ("tồn", "kho", "thùng", "hộp", "bao", "két", "lốc", "lẻ")),
    ("- Giá trị hàng tồn kho", ("giá trị tồn", "giá trị hàng tồn", "tồn kho", "vốn tồn", "tồn")),
    ("- Mặt hàng hết hàng cuối ngày", ("hết hàng", "bằng 0", "tồn = 0", "tồn bằng 0")),
    ("- Mặt hàng không bán được trong kỳ", (" ế", "hàng ế", "món ế", "không bán được", "chưa bán được", "không có đơn")),
    ("- Giá bán ", ("giá bán", "đơn giá", "bán giá", "giá bao nhiêu")),
    ("- Hiệu ứng tăng giá", ("tăng giá", "đổi giá", "bảng giá", "giá mới")),
    ("- Giá vốn:", ("giá vốn", "tiền vốn", "lãi", "lợi nhuận", "lời")),
    ("- Lãi gộp:", ("lãi", "lợi nhuận", "lời", "gộp", "ròng")),
    ("- Lãi ròng một tháng:", ("lãi ròng", "lợi nhuận ròng", "chi phí", "lãi", "lời")),
]

_DEBT_RE = re.compile(
    r"(?:^|\W)(?:nợ|công nợ|trả góp|tiền góp|kỳ góp|mua chịu|bán chịu|thu nợ|trả nợ|trả trước|chưa trả|còn thiếu|quá hạn|tuổi nợ|cod|phải trả|phải thu)(?:$|\W)",
    re.IGNORECASE,
)
_INV_RE = re.compile(
    r"(?:^|\W)(?:tồn kho|tồn|kho hàng|trong kho|nhập hàng|phiếu nhập|tiền nhập|giá nhập|nhập|giá vốn|tiền vốn|lãi gộp|lãi ròng|tiền lãi|lãi|lợi nhuận|lời nhất|tiền lời|hàng lời|chi phí|hàng ế|món ế|bị ế|ế|không bán được|hết hàng|hết hạn|hạn dùng|cận date|lô hàng|mã lô|lô|tăng giá|bảng giá|giá bán|đơn giá|nhà cung cấp|ncc|phần lẻ)(?:$|\W)",
    re.IGNORECASE,
)


def compact_markdown_tables(md_text: str) -> str:
    """Convert verbose Markdown tables into compact single-line rules while preserving 100% of rule wording."""
    out_lines: list[str] = []
    for raw in md_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("|") and set(line.replace("|", "").replace("-", "").replace(":", "").strip()) == set():
            continue
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) == 2:
                left, right = cells
                if left.lower() in ("luật", "cách nói", "cách ghi", "từ") and right.lower() in ("mặc định", "nghĩa", "hiểu là"):
                    continue
                out_lines.append(f"- {left}: {right}")
                continue
            if len(cells) == 4 and cells[0].lower() == "type":
                continue
            if len(cells) == 4:
                # Section 9 format table: | type | Format | Đúng | Sai | -> crisp 1-line format spec
                t_name, fmt, ok_ex, _bad_ex = cells
                first_ex = ok_ex.split(",")[0].strip() if ok_ex else ""
                ex_str = f" (VD: {first_ex})" if first_ex and len(first_ex) <= 35 else ""
                out_lines.append(f"- `{t_name}`: {fmt}{ex_str}")
                continue
            out_lines.append(" | ".join(cells))
        else:
            if line.startswith("Trường `reason` không bắt buộc") or line.startswith("Luật riêng của từng ngành"):
                continue
            out_lines.append(line)
    return "\n".join(out_lines)


def _prune_conditional_lines(section_text: str, hint_lower: str) -> str:
    kept: list[str] = []
    for line in section_text.splitlines():
        skip = False
        for prefix, triggers in _CONDITIONAL_BULLET_TRIGGERS:
            if line.startswith(prefix) and not any(t in hint_lower for t in triggers):
                skip = True
                break
        if not skip:
            kept.append(line)
    return "\n".join(kept)


@dataclass
class ParsedRulebook:
    raw_text: str
    intro: str
    sections: dict[str, str]          # e.g. "1": "## 1. Đơn hàng...\n..."
    industries: dict[str, str]        # heading_lower -> "### Cà phê\n..."

    @classmethod
    def from_file(cls, path: Path) -> ParsedRulebook:
        text = path.read_text(encoding="utf-8")
        parts = re.split(r"(?m)^(?=##\s+)", text)
        intro = compact_markdown_tables(parts[0]) if parts else ""
        sections: dict[str, str] = {}
        industries: dict[str, str] = {}

        for part in parts[1:]:
            first_line = part.splitlines()[0].strip()
            m = re.match(r"^##\s+(\d+)\.", first_line)
            sec_key = m.group(1) if m else first_line
            if sec_key == "6":
                sub_parts = re.split(r"(?m)^(?=###\s+)", part)
                sections["6_header"] = compact_markdown_tables(sub_parts[0])
                for sp in sub_parts[1:]:
                    h = sp.splitlines()[0].replace("###", "").strip().lower()
                    industries[h] = compact_markdown_tables(sp)
            else:
                sections[sec_key] = compact_markdown_tables(part)

        return cls(raw_text=text, intro=intro, sections=sections, industries=industries)

    def _select_industries(self, biz_low: str, q_low: str) -> list[str]:
        scored: list[tuple[int, str]] = []
        combined = f"{biz_low}\n{q_low}"
        for ind_name, ind_body in self.industries.items():
            kws = _INDUSTRY_KEYWORDS.get(ind_name, [ind_name])
            score = 0
            if ind_name in biz_low:
                score += 4
            if ind_name in q_low:
                score += 3
            score += sum(2 for kw in kws if kw in biz_low)
            score += sum(1 for kw in kws if kw in q_low)
            if score > 0 or any(kw in combined for kw in kws):
                scored.append((max(score, 1), ind_body))
        scored.sort(key=lambda x: x[0], reverse=True)
        if not scored:
            return []
        # Keep primary shop industry (+ secondary only if strongly matched)
        selected = [scored[0][1]]
        if len(scored) > 1 and scored[1][0] >= max(3, scored[0][0] - 1):
            selected.append(scored[1][1])
        return selected

    def render_for_context(self, business_hint_text: str, question_text: str = "", max_chars: int = 7800) -> str:
        """Render complete universal rules (§1-§3, §7-§10) + matched §6 industry + relevant §4/§5 within max_chars."""
        biz_low = business_hint_text.lower()
        q_low = question_text.lower()
        combined_low = f"{biz_low}\n{q_low}"

        matched_industries = self._select_industries(biz_low, q_low)
        needs_sec4 = bool(_DEBT_RE.search(q_low))
        needs_sec5 = bool(_INV_RE.search(q_low))

        def _assemble(
            include_s4: bool,
            include_s5: bool,
            fallback_all_ind: bool,
            prune_lines: bool,
            allowed_sections: set[str] | None = None,
        ) -> str:
            chunks: list[str] = [self.intro]
            for key in sorted(
                (k for k in self.sections if k != "6_header"),
                key=lambda x: int(x) if x.isdigit() else 999,
            ):
                if allowed_sections is not None and key not in allowed_sections:
                    continue
                if key == "4" and not include_s4:
                    continue
                if key == "5" and not include_s5:
                    continue
                if key == "7" and self.industries:
                    if matched_industries:
                        chunks.append(self.sections.get("6_header", "## 6. Theo ngành"))
                        chunks.extend(matched_industries)
                    elif fallback_all_ind:
                        chunks.append(self.sections.get("6_header", "## 6. Theo ngành"))
                        chunks.extend(self.industries.values())
                sec_txt = self.sections[key]
                if prune_lines and key in ("1", "2", "3", "5"):
                    sec_txt = _prune_conditional_lines(sec_txt, combined_low if key == "1" else q_low)
                chunks.append(sec_txt)
            return "\n\n".join(c for c in chunks if c)

        full_candidate = _assemble(True, True, True, False)
        if len(full_candidate) <= max_chars:
            return full_candidate

        sec_pruned = _assemble(needs_sec4, needs_sec5, False, False)
        if len(sec_pruned) <= max_chars:
            return sec_pruned

        c3 = _assemble(needs_sec4, needs_sec5, False, True)
        if len(c3) <= max_chars or max_chars >= 7000:
            return c3

        # When prompt budget is tight (< 7000 chars): Section 9 (submission scoring descriptions) is dropped first.
        allowed_without_9 = {"1", "2", "3", "4", "5", "7", "8", "10"}
        c4 = _assemble(needs_sec4, needs_sec5, False, True, allowed_sections=allowed_without_9)
        if len(c4) <= max_chars:
            return c4

        # Strict topical section selection
        needs_sec1 = bool(re.search(r"doanh thu|đơn hàng|tiền|bán|huỷ|trả|chiết khấu|giảm giá|tổng tiền|giá trị", q_low))
        needs_sec2 = bool(re.search(r"hôm|ngày|tháng|quý|năm|tuần|thời gian|lịch|tết", q_low))
        needs_sec3 = bool(re.search(r"bán chạy|top|hạng|xếp hạng|nhiều\b.*?\bnhất|ít\b.*?\bnhất|cao\b.*?\bnhất|thấp\b.*?\bnhất|lớn\b.*?\bnhất|bé\b.*?\bnhất", q_low))

        allowed_targeted = {"7"}
        if needs_sec1:
            allowed_targeted.add("1")
        if needs_sec2:
            allowed_targeted.add("2")
        if needs_sec3:
            allowed_targeted.add("3")
        if needs_sec4:
            allowed_targeted.add("4")
        if needs_sec5:
            allowed_targeted.add("5")
        c5 = _assemble(needs_sec4, needs_sec5, False, True, allowed_sections=allowed_targeted)
        if len(c5) <= max_chars:
            return c5

        # Guaranteed hard cut at paragraph boundary
        truncated = c5[:max_chars]
        if "\n\n" in truncated:
            return truncated.rsplit("\n\n", 1)[0]
        return truncated


class CalendarResolver:
    """Exact solar-lunar calendar & Rulebook §2 relative time window calculator."""

    def __init__(self, calendar_csv_path: Path) -> None:
        self.rows: list[dict[str, Any]] = []
        self.by_date: dict[str, dict[str, Any]] = {}
        if calendar_csv_path.exists():
            with calendar_csv_path.open("r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for r in reader:
                    item = {
                        "date": r["date"].strip(),
                        "weekday": int(r["weekday"]),
                        "lunar_day": int(r["lunar_day"]),
                        "lunar_month": int(r["lunar_month"]),
                        "lunar_year": int(r["lunar_year"]),
                        "lunar_leap": r["lunar_leap"].strip().lower() == "true",
                        "holiday": r.get("holiday", "").strip(),
                    }
                    self.rows.append(item)
                    self.by_date[item["date"]] = item
        self.tet_windows = self._compute_tet_windows()

    def _compute_tet_windows(self) -> dict[int, dict[str, str]]:
        lunar_years = sorted({r["lunar_year"] for r in self.rows})
        windows: dict[int, dict[str, str]] = {}
        for ly in lunar_years:
            starts = [
                r["date"]
                for r in self.rows
                if r["lunar_year"] == ly - 1 and r["lunar_month"] == 12 and r["lunar_day"] == 23
            ]
            ends = [
                r["date"]
                for r in self.rows
                if r["lunar_year"] == ly and r["lunar_month"] == 1 and r["lunar_day"] == 10 and not r["lunar_leap"]
            ]
            if starts and ends:
                s_date = dt.date.fromisoformat(starts[-1])
                e_date = dt.date.fromisoformat(ends[0])
                n_days = (e_date - s_date).days + 1
                pre_start = s_date - dt.timedelta(days=n_days)
                pre_end = s_date - dt.timedelta(days=1)
                windows[ly] = {
                    "tet_start": s_date.isoformat(),
                    "tet_end": e_date.isoformat(),
                    "days": str(n_days),
                    "pre_tet_start": pre_start.isoformat(),
                    "pre_tet_end": pre_end.isoformat(),
                }
        return windows

    def resolve_as_of(self, as_of_date_str: str) -> dict[str, Any]:
        today = dt.date.fromisoformat(as_of_date_str)
        yesterday = today - dt.timedelta(days=1)

        # Week runs Monday (0) .. Sunday (6)
        this_week_start = today - dt.timedelta(days=today.weekday())
        last_week_end = this_week_start - dt.timedelta(days=1)
        last_week_start = last_week_end - dt.timedelta(days=6)

        # Month windows
        this_month_start = today.replace(day=1)
        if today.month == 1:
            prev_y, prev_m = today.year - 1, 12
        else:
            prev_y, prev_m = today.year, today.month - 1
        prev_last_day = pycal.monthrange(prev_y, prev_m)[1]
        prev_month_start = dt.date(prev_y, prev_m, 1)
        prev_month_same_day_end = dt.date(prev_y, prev_m, min(today.day, prev_last_day))
        prev_month_full_end = dt.date(prev_y, prev_m, prev_last_day)

        ytd_start = dt.date(today.year, 1, 1)
        lunar_info = self.by_date.get(as_of_date_str, {})

        return {
            "as_of_date": today.isoformat(),
            "weekday_mon1_sun7": today.isoweekday(),
            "lunar_today": (
                f"{lunar_info.get('lunar_day')}/{lunar_info.get('lunar_month')}/{lunar_info.get('lunar_year')}"
                if lunar_info else "unknown"
            ),
            "yesterday": yesterday.isoformat(),
            "this_week": f"{this_week_start.isoformat()} .. {today.isoformat()}",
            "last_week": f"{last_week_start.isoformat()} .. {last_week_end.isoformat()}",
            "this_month": f"{this_month_start.isoformat()} .. {today.isoformat()}",
            "prev_month_same_days_for_comparison": f"{prev_month_start.isoformat()} .. {prev_month_same_day_end.isoformat()}",
            "prev_month_full": f"{prev_month_start.isoformat()} .. {prev_month_full_end.isoformat()}",
            "ytd": f"{ytd_start.isoformat()} .. {today.isoformat()}",
            "tet_windows": self.tet_windows,
        }
