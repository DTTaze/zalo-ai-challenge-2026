"""Comprehensive Query Normalization for Vietnamese Tabular QA.

Covers:
1. Stripping emojis and decorative icons.
2. Protecting quoted entities, dates, IDs, product codes.
3. Normalizing business abbreviations (dthu, sl, ck, tm, hd...).
4. Normalizing youth teencode (cko, wán, mik, kó, nhìu, nhứt, zô, trog, ktra, jum, jùm...).
5. Normalizing regional dialects (Central & Southern: hôm ni, bữa ni, bữa qua, rứa, mô, mần...).
6. Correcting common accidental Telex typing artifacts (cuwar, hangf, toongr...).
"""
from __future__ import annotations

import re

# Emoji and decorative symbol regex
_EMOJI_PATTERN = re.compile(
    r"[\U00010000-\U0010ffff]|[\u2600-\u27bf]|[\u2300-\u23ff]|[\u2b50-\u2b55]|[\u203c-\u2049]|[\u25aa-\u25fe]"
)

# Ordered normalization rules: (pattern, replacement)
_RULES: list[tuple[re.Pattern[str], str]] = [
    # --- Regional Dialect Phrases (Multi-word First) ---
    (re.compile(r"\b(hom ni|hôm ni|bữa ni|bua ni|bữa nay|bua nay)\b", re.IGNORECASE), "hôm nay"),
    (re.compile(r"\b(bữa qua|bua qua|hôm qua|hqua)\b", re.IGNORECASE), "hôm qua"),
    (re.compile(r"\b(hôm tê|bữa tê|hom te|bua te)\b", re.IGNORECASE), "hôm kia"),
    (re.compile(r"\b(tuan roi|tuần rồi)\b", re.IGNORECASE), "tuần trước"),
    (re.compile(r"\b(thang lien trc|tháng liền trước)\b", re.IGNORECASE), "tháng trước"),
    (re.compile(r"\b(tất cả|total)\b", re.IGNORECASE), "tổng cộng"),
    (re.compile(r"\b(hàng|món|sp|ai|ở|nơi)\s+mô\b", re.IGNORECASE), r"\1 nào"),
    (re.compile(r"\b(rứa|rứa nè|rứa hè)\b", re.IGNORECASE), "thế"),
    (re.compile(r"\b(mần)\b", re.IGNORECASE), "làm"),

    # --- Teencode Action / Check Words ---
    (re.compile(r"\b(ktra|k\.tra|kiem tra|kiểm tra|check)\s+(jum|jùm|giùm|gium|giup|giúp)\b", re.IGNORECASE), "kiểm tra giúp"),
    (re.compile(r"\b(ktra|k\.tra)\b", re.IGNORECASE), "kiểm tra"),
    (re.compile(r"\b(jum|jùm|gium|giùm)\b", re.IGNORECASE), "giúp"),
    (re.compile(r"\b(cko)\b", re.IGNORECASE), "cho"),
    (re.compile(r"\b(wán)\b", re.IGNORECASE), "quán"),
    (re.compile(r"\b(mik)\b", re.IGNORECASE), "mình"),
    (re.compile(r"\b(dzạ|zạ)\b", re.IGNORECASE), "dạ"),
    (re.compile(r"\b(kác)\b", re.IGNORECASE), "các"),
    (re.compile(r"\b(kó)\b", re.IGNORECASE), "có"),
    (re.compile(r"\b(nhìu|nhìu)\b", re.IGNORECASE), "nhiều"),
    (re.compile(r"\b(nhứt)\b", re.IGNORECASE), "nhất"),
    (re.compile(r"\b(zô)\b", re.IGNORECASE), "vào"),
    (re.compile(r"\b(trog)\b", re.IGNORECASE), "trong"),
    (re.compile(r"\b(đag|dag)\b", re.IGNORECASE), "đang"),
    (re.compile(r"\b(bít|pít)\b", re.IGNORECASE), "biết"),
    (re.compile(r"\b(mun)\b", re.IGNORECASE), "muốn"),
    (re.compile(r"\b(z|zậy|dậy)\b", re.IGNORECASE), "vậy"),
    (re.compile(r"\b(hen|hén|nhen|nhe)\b", re.IGNORECASE), "nhé"),
    (re.compile(r"\b(thui)\b", re.IGNORECASE), "thôi"),
    (re.compile(r"\b(hơm|hở|hẻ|hem)\b", re.IGNORECASE), "hả"),
    (re.compile(r"\b(k|ko|hok|khum)\b", re.IGNORECASE), "không"),
    (re.compile(r"\b(dc|đc)\b", re.IGNORECASE), "được"),
    (re.compile(r"\b(vs)\b", re.IGNORECASE), "với"),
    (re.compile(r"\b(trc)\b", re.IGNORECASE), "trước"),

    # --- Quantifiers & Common Slang ---
    (re.compile(r"\bbao\s+nhiu\b", re.IGNORECASE), "bao nhiêu"),
    (re.compile(r"\b(bnhiu|bnhieu|bn)\b", re.IGNORECASE), "bao nhiêu"),
    (re.compile(r"\b(?<!bao\s)(nhiu)\b", re.IGNORECASE), "bao nhiêu"),
    (re.compile(r"\b(may)\b", re.IGNORECASE), "mấy"),
    (re.compile(r"\b(j)\b", re.IGNORECASE), "gì"),

    # --- Business Domain Abbreviations ---
    (re.compile(r"\b(dthu|d\.thu|d\/thu|dt)\b", re.IGNORECASE), "doanh thu"),
    (re.compile(r"\b(sp)\b", re.IGNORECASE), "sản phẩm"),
    (re.compile(r"\b(mat hang)\b", re.IGNORECASE), "mặt hàng"),
    (re.compile(r"\b(kh)\b", re.IGNORECASE), "khách hàng"),
    (re.compile(r"\b(nv)\b", re.IGNORECASE), "nhân viên"),
    (re.compile(r"\b(ch)\b", re.IGNORECASE), "cửa hàng"),
    (re.compile(r"\b(ck)\b", re.IGNORECASE), "chuyển khoản"),
    (re.compile(r"\b(tm)\b", re.IGNORECASE), "tiền mặt"),
    (re.compile(r"\b(hd|hđ)\b", re.IGNORECASE), "hóa đơn"),
    (re.compile(r"\b(sl|s\.l|s\/l)\b", re.IGNORECASE), "số lượng"),
    (re.compile(r"\b(tgian|t\/g)\b", re.IGNORECASE), "thời gian"),

    # --- Temporal Abbreviations ---
    (re.compile(r"\b(hnay)\b", re.IGNORECASE), "hôm nay"),
    (re.compile(r"(?:\b(?:tháng|th|t)\s*)?([1-9]|1[0-2])/(?:20)?(2[4-9])\b", re.IGNORECASE), r"tháng \1 năm 20\2"),
    (re.compile(r"\bth\s*([1-9]|1[0-2])\b", re.IGNORECASE), r"tháng \1"),
    (re.compile(r"\bth(\d{1,2})\b", re.IGNORECASE), r"tháng \1"),
    (re.compile(r"\bq(\d)\b", re.IGNORECASE), r"quý \1"),

    # --- Accidental Telex Typing Corrections ---
    (re.compile(r"\b(tieenf)\b", re.IGNORECASE), "tiền"),
    (re.compile(r"\b(thangs)\b", re.IGNORECASE), "tháng"),
    (re.compile(r"\b(hangf)\b", re.IGNORECASE), "hàng"),
    (re.compile(r"\b(cuwar|cuar)\b", re.IGNORECASE), "cửa"),
    (re.compile(r"\b(ddown)\b", re.IGNORECASE), "đơn"),
    (re.compile(r"\b(ddoof)\b", re.IGNORECASE), "đồ"),
    (re.compile(r"\b(toongr)\b", re.IGNORECASE), "tổng"),
    (re.compile(r"\b(soos)\b", re.IGNORECASE), "số"),
    (re.compile(r"\b(nhieeu)\b", re.IGNORECASE), "nhiều"),
    (re.compile(r"\b(bans)\b", re.IGNORECASE), "bán"),
    (re.compile(r"\b(tooi)\b", re.IGNORECASE), "tôi"),
    (re.compile(r"\b(nhoms)\b", re.IGNORECASE), "nhóm"),
    (re.compile(r"\b(dduwowcj)\b", re.IGNORECASE), "được"),
    (re.compile(r"\b(vaayj)\b", re.IGNORECASE), "vậy"),
    (re.compile(r"\b(hoom)\b", re.IGNORECASE), "hôm"),
    (re.compile(r"\b(naof)\b", re.IGNORECASE), "nào"),
    (re.compile(r"\b(bieets)\b", re.IGNORECASE), "biết"),
    (re.compile(r"\b(giumf)\b", re.IGNORECASE), "giúp"),
    (re.compile(r"\b(nhaats)\b", re.IGNORECASE), "nhất"),
    (re.compile(r"\b(heets)\b", re.IGNORECASE), "hết"),
    (re.compile(r"\b(gias)\b", re.IGNORECASE), "giá"),
    (re.compile(r"\b(leen)\b", re.IGNORECASE), "lên"),
    (re.compile(r"\b(khachs)\b", re.IGNORECASE), "khách"),
    (re.compile(r"\b(bij)\b", re.IGNORECASE), "bị"),
    (re.compile(r"\b(maays)\b", re.IGNORECASE), "mấy"),
    (re.compile(r"\b(ngayf)\b", re.IGNORECASE), "ngày"),
    (re.compile(r"\b(cos)\b", re.IGNORECASE), "có"),
    (re.compile(r"\b(ddos)\b", re.IGNORECASE), "đó"),
    (re.compile(r"\b(mawtj)\b", re.IGNORECASE), "mặt"),
    (re.compile(r"\b(ddieenj)\b", re.IGNORECASE), "điện"),
    (re.compile(r"\b(laf)\b", re.IGNORECASE), "là"),
    (re.compile(r"\b(cungf)\b", re.IGNORECASE), "cùng"),
    (re.compile(r"\b(hown)\b", re.IGNORECASE), "hơn"),
    (re.compile(r"\b(ees)\b", re.IGNORECASE), "ế"),
    (re.compile(r"\b(sangs)\b", re.IGNORECASE), "sáng"),
    (re.compile(r"\b(chieur)\b", re.IGNORECASE), "chiều"),
    (re.compile(r"\b(coongj)\b", re.IGNORECASE), "cộng"),
    (re.compile(r"\b(mooix)\b", re.IGNORECASE), "mỗi"),
    (re.compile(r"\b(nhaapj)\b", re.IGNORECASE), "nhập"),
    (re.compile(r"\b(veef)\b", re.IGNORECASE), "về"),
    (re.compile(r"\b(leej)\b", re.IGNORECASE), "lẻ"),
    (re.compile(r"\b(khoong)\b", re.IGNORECASE), "không"),
    (re.compile(r"\b(ddax)\b", re.IGNORECASE), "đã"),
    (re.compile(r"\b(gaanf)\b", re.IGNORECASE), "gần"),
    (re.compile(r"\b(quaan)\b", re.IGNORECASE), "quán"),
    (re.compile(r"\b(cuoois)\b", re.IGNORECASE), "cuối"),
    (re.compile(r"\b(tir)\b", re.IGNORECASE), "từ"),
    (re.compile(r"\b(giamr)\b", re.IGNORECASE), "giảm"),
    (re.compile(r"\b(vaof)\b", re.IGNORECASE), "vào"),
]


def normalize_vietnamese_query(query: str) -> str:
    """Normalize colloquial Vietnamese abbreviations, teencode, dialect, and icons.

    Guarantees:
    - Emojis and icons are completely removed.
    - Entities enclosed in quotes, codes like KH0001, and dates are preserved untouched.
    - Slang and teencode are converted to standard Vietnamese business terms.
    """
    if not query or not isinstance(query, str):
        return ""

    # Step 1: Strip emojis and decorative icons
    text = _EMOJI_PATTERN.sub("", query)
    text = text.strip()

    # Step 2: Protect entities, codes, and dates
    protected: dict[str, str] = {}
    counter = 0

    def _protect(match: re.Match[str]) -> str:
        nonlocal counter
        key = f"__PROTECTED_{counter}__"
        counter += 1
        protected[key] = match.group(0)
        return key

    # Protect quoted strings (e.g. "SH Mode", 'Mì Hảo Hảo')
    text = re.sub(r'("[^"]+"|\'[^\']+\')', _protect, text)
    # Protect dates like DD/MM/YYYY or YYYY-MM-DD
    text = re.sub(r"\b\d{1,4}[-/]\d{1,2}[-/]\d{1,4}\b", _protect, text)
    # Protect customer/order/product alphanumeric codes like KH0001, ORD123, SH
    text = re.sub(r"\b[A-Z]{2,}\d+\b", _protect, text)

    # Step 3: Apply normalization rules
    for pattern, replacement in _RULES:
        text = pattern.sub(replacement, text)

    # Step 4: Restore protected tokens
    for key, original in protected.items():
        text = text.replace(key, original)

    # Step 5: Clean extra whitespace
    text = re.sub(r"\s+", " ", text).strip()

    return text
