"""Tool-first ChatGPT Web agent with the existing Python sandbox as fallback."""

from __future__ import annotations

import asyncio
import calendar as calendar_module
import dataclasses
import json
import logging
import re
import time
import unicodedata
from pathlib import Path
from typing import Any

from src.agents.agent import solve_question
from src.agents.prompts.tool_decision import build_tool_guide, decision_json_schema
from src.agents.question_budget import BudgetedClient, QuestionBudget, QuestionBudgetExceeded
from src.data.data_store import BusinessStore
from src.data.query_tools import ToolPlanError, execute_tool
from src.domain.few_shot_router import FewShotRouter
from src.domain.query_normalizer import normalize_vietnamese_query
from src.domain.rulebook import CalendarResolver, ParsedRulebook
from src.domain.sanitizer import sanitize_submission_record
from src.domain.verifier import verify_decision
from src.providers.local_vllm import LocalVLLMContextLengthError, LocalVLLMUnavailableError


logger = logging.getLogger("datamate.tool_agent")

_RELATIVE_PERIODS = {
    "today", "yesterday", "this_week", "last_week", "this_month", "previous_month",
    "previous_month_same_days", "ytd", "as_of", "last_n_days", "month", "quarter", "year",
}


def _bind_as_of(value: Any, expected: str) -> None:
    """Never let a model substitute a different 'today' for the question's date."""
    if isinstance(value, list):
        for item in value:
            _bind_as_of(item, expected)
    elif isinstance(value, dict):
        if "as_of_date" in value and value["as_of_date"] != expected:
            raise ToolPlanError(f"as_of_date must be {expected}")
        if value.get("kind") in _RELATIVE_PERIODS and "as_of_date" not in value:
            value["as_of_date"] = expected
        for item in value.values():
            _bind_as_of(item, expected)


def _fold_for_match(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.casefold())
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn").replace("đ", "d")


def _column_by_alias(columns: list[str], aliases: tuple[str, ...]) -> str | None:
    folded = {_fold_for_match(column).replace("_", " "): column for column in columns}
    for alias in aliases:
        match = folded.get(_fold_for_match(alias).replace("_", " "))
        if match:
            return match
    return None


def _question_month_period(question: str, column: str, as_of_date: str) -> dict[str, Any] | None:
    match = re.search(r"\bthang\s*(\d{1,2})\s*(?:/|nam\s*)?(\d{4})\b", _fold_for_match(question))
    if not match:
        return None
    month, year = int(match.group(1)), int(match.group(2))
    if not 1 <= month <= 12:
        return None
    last_day = calendar_module.monthrange(year, month)[1]
    return {
        "column": column,
        "from": f"{year:04d}-{month:02d}-01",
        "to": f"{year:04d}-{month:02d}-{last_day:02d}",
        "as_of_date": as_of_date,
    }


def _long_text_filter_value(args: dict[str, Any]) -> str | None:
    candidates = []
    for item in args.get("filters") or []:
        value = item.get("value") if isinstance(item, dict) else None
        if isinstance(value, str) and len(value.strip()) >= 5 and not re.match(r"^\d{4}-\d{2}", value.strip()):
            folded = _fold_for_match(value)
            if folded not in {"huy", "xong", "hoan thanh", "ca sang", "ca chieu"}:
                candidates.append(value.strip())
    return max(candidates, key=len) if candidates else None


def _join_keys(left_columns: list[str], right_columns: list[str], business_key: str | None, entity_key: str) -> tuple[list[str], list[str]]:
    left_key = _column_by_alias(left_columns, (entity_key,)) or entity_key
    right_key = _column_by_alias(right_columns, (entity_key,)) or entity_key
    left = [left_key]
    right = [right_key]
    if business_key:
        left_business = _column_by_alias(left_columns, (business_key,))
        right_business = _column_by_alias(right_columns, (business_key,))
        if left_business and right_business:
            left.insert(0, left_business)
            right.insert(0, right_business)
    return left, right


def _compile_schema_plan(
    decision: dict[str, Any], question: str, as_of_date: str, store: BusinessStore | None,
) -> None:
    """Compile two common multi-table intents from actual catalog columns."""
    if store is None or decision.get("mode") != "tool" or not isinstance(decision.get("args"), dict):
        return
    args = decision["args"]
    folded_question = _fold_for_match(question)
    metric = args.get("metric")
    is_weighted_import = (
        "gia nhap binh quan" in folded_question
        and isinstance(metric, dict) and metric.get("op") == "weighted_avg"
    )
    asks_quantity = (
        "ban ra bao nhieu" in folded_question
        or bool(re.search(r"\bbao nhieu\s+(?:dia|chai|hop|san pham|mon)\b", folded_question))
    )
    is_item_quantity = asks_quantity and isinstance(metric, dict) and metric.get("op") == "sum"
    is_top_customer_orders = (
        "khach" in folded_question and "so don" in folded_question
        and any(phrase in folded_question for phrase in ("nhieu nhat", "cao nhat", "top"))
    )
    if not is_weighted_import and not is_item_quantity and not is_top_customer_orders:
        return
    catalog = store.catalog()
    table_columns = {
        name: list(meta.get("columns") or [])
        for name, meta in catalog.items()
        if isinstance(meta, dict) and isinstance(meta.get("columns"), list)
    }
    if not table_columns:
        return

    metric_columns = metric.get("columns") if isinstance(metric, dict) else None
    if not isinstance(metric_columns, list):
        metric_column = metric.get("column") if isinstance(metric, dict) else None
        metric_columns = [metric_column] if isinstance(metric_column, str) else []
    metric_columns = [column.rsplit(".", 1)[-1] for column in metric_columns if isinstance(column, str)]

    # Weighted import cost: detail metric + receipt header + product dimension.
    if is_weighted_import:
        base_candidates = [
            name for name, columns in table_columns.items()
            if metric_columns and all(_column_by_alias(columns, (column,)) for column in metric_columns)
        ]
        base = next((name for name in args.get("tables") or [] if name in base_candidates), None)
        base = base or next((name for name in base_candidates if "nhap" in _fold_for_match(name)), None)
        if not base:
            return
        base_columns = table_columns[base]
        receipt_key = _column_by_alias(base_columns, ("MaPhieuNhap", "Mã phiếu nhập", "Mã nhập hàng"))
        product_key = _column_by_alias(base_columns, ("MaHangHoa", "Mã hàng", "Mã sản phẩm"))
        business_key = _column_by_alias(base_columns, ("IDCuaHang", "Mã cửa hàng"))
        if not receipt_key or not product_key:
            return

        header_choice = None
        for name, columns in table_columns.items():
            if name == base or not _column_by_alias(columns, (receipt_key,)):
                continue
            date_col = _column_by_alias(columns, ("NgayNhapKho", "Ngày nhập kho", "Thời gian", "Ngày nhập"))
            status_col = _column_by_alias(columns, ("TinhTrang", "Trạng thái", "Kết quả"))
            if date_col:
                header_choice = (name, columns, date_col, status_col)
                if "phieu" in _fold_for_match(name) or "nhap hang" in _fold_for_match(name):
                    break
        product_choice = None
        for name, columns in table_columns.items():
            if name == base or not _column_by_alias(columns, (product_key,)):
                continue
            name_col = _column_by_alias(columns, ("TenGoi", "Tên hàng", "Tên sản phẩm", "Mặt hàng", "Sản phẩm"))
            if name_col:
                product_choice = (name, columns, name_col)
                if any(token in _fold_for_match(name) for token in ("san pham", "hang hoa", "mat hang")):
                    break
        product_value = _long_text_filter_value(args)
        if not header_choice or not product_choice or not product_value:
            return
        header_name, header_columns, date_col, status_col = header_choice
        product_name, product_columns, name_col = product_choice
        h_left, h_right = _join_keys(base_columns, header_columns, business_key, receipt_key)
        p_left, p_right = _join_keys(base_columns, product_columns, business_key, product_key)
        joins = [
            {"table": header_name, "left_on": h_left, "right_on": h_right,
             "columns": [column for column in (date_col, status_col) if column]},
            {"table": product_name, "left_on": p_left, "right_on": p_right, "columns": [name_col]},
        ]
        args.clear()
        args.update({
            "tables": [base],
            "join": joins,
            "filters": [
                {"column": f"dim__{name_col}", "op": "contains", "value": product_value},
                *([{"column": f"dim__{status_col}", "op": "not_contains", "value": "huỷ"}] if status_col else []),
            ],
            "period": _question_month_period(question, f"dim__{date_col}", as_of_date),
            "metric": metric,
        })
        decision["tool"] = "aggregate"
        return

    # Quantity sold for one named item: line table + order header.
    if is_item_quantity:
        product_value = _long_text_filter_value(args)
        month_match = re.search(r"\bthang\s*(\d{1,2})\s*(?:/|nam\s*)?(\d{4})\b", folded_question)
        requested_month_year = (
            (int(month_match.group(1)), int(month_match.group(2))) if month_match else None
        )
        base_candidates = []
        for name, columns in table_columns.items():
            metric_col = _column_by_alias(columns, tuple(metric_columns)) if metric_columns else None
            item_col = _column_by_alias(columns, ("Tên hàng", "Tên sản phẩm", "Mặt hàng", "Sản phẩm", "TenGoi"))
            order_col = _column_by_alias(columns, ("Mã hóa đơn", "Mã đơn hàng", "MaHoaDon", "Mã đơn"))
            if metric_col and item_col and order_col:
                base_candidates.append((name, columns, metric_col, item_col, order_col))
        if not base_candidates or not product_value:
            return
        base_info = next(
            (item for item in base_candidates if any(t in _fold_for_match(item[0]) for t in ("hoa don chi tiet", "chi tiet hoa don"))),
            base_candidates[0],
        )
        base, base_columns, metric_col, item_col, order_col = base_info
        listed = list(args.get("tables") or [])
        headers = []
        for name, columns in table_columns.items():
            if name == base or not _column_by_alias(columns, (order_col,)):
                continue
            date_col = _column_by_alias(columns, ("Thời gian", "Ngày đặt hàng", "Ngày lập", "Ngày bán", "Ngày"))
            status_col = _column_by_alias(columns, ("Trạng thái", "TinhTrang", "Kết quả"))
            if date_col and status_col:
                score = (2 if name in listed else 0) + (1 if "hoa don" in _fold_for_match(name) else 0)
                if requested_month_year:
                    month, year = requested_month_year
                    if re.search(rf"(?:^|\D)0?{month}\D+{year}(?:\D|$)", name):
                        score += 6
                headers.append((score, name, columns, date_col, status_col))
        if not headers:
            return
        _, header, header_columns, date_col, status_col = max(headers, key=lambda item: item[0])
        args.clear()
        args.update({
            "tables": [base],
            "prep": {"dedupe_exact": True},
            "join": {"table": header, "left_on": order_col,
                     "right_on": _column_by_alias(header_columns, (order_col,)),
                     "columns": [date_col, status_col]},
            "filters": [
                {"column": item_col, "op": "eq", "value": product_value},
                {"column": f"dim__{status_col}", "op": "not_contains", "value": "huỷ"},
            ],
            "period": _question_month_period(question, f"dim__{date_col}", as_of_date),
            "metric": {**metric, "column": metric_col, "number_kind": "qty"},
        })
        decision["tool"] = "aggregate"
        return

    if is_top_customer_orders:
        original_tables = list(args.get("tables") or [])
        candidates = []
        for name, columns in table_columns.items():
            customer_col = _column_by_alias(columns, (
                "Khách hàng", "Tên khách hàng", "Tên khách", "Khách", "Customer",
            ))
            order_col = _column_by_alias(columns, ("Mã đơn hàng", "Mã hóa đơn", "MaHoaDon", "Mã đơn"))
            date_col = _column_by_alias(columns, ("Thời gian", "Ngày", "Ngày đặt hàng", "Ngày lập", "Ngày bán"))
            status_col = _column_by_alias(columns, ("Trạng thái", "Trạng thái đơn", "TinhTrang", "Kết quả"))
            if customer_col and order_col and date_col:
                score = (3 if name in original_tables else 0) + (1 if "hoa don" in _fold_for_match(name) else 0)
                candidates.append((score, name, customer_col, order_col, date_col, status_col))
        if not candidates:
            return
        _, table, customer_col, order_col, date_col, status_col = max(candidates, key=lambda item: item[0])
        filters = [{
            "column": customer_col,
            "op": "not_in",
            "value": ["khách lẻ", "kl", "lẻ", "le", "vãng lai", "khách vãng lai", "walk-in", "walk in"],
        }]
        if status_col:
            filters.append({"column": status_col, "op": "not_contains", "value": "huỷ"})
        args.clear()
        args.update({
            "tables": [table],
            "filters": filters,
            "period": _question_month_period(question, date_col, as_of_date),
            "metric": {"op": "count_distinct", "column": order_col},
            "group_by": [customer_col],
            "sort": "desc",
            "limit": 1,
        })
        decision["tool"] = "aggregate"


def _repair_common_tool_args(
    decision: dict[str, Any], question: str, as_of_date: str, store: BusinessStore | None = None,
) -> None:
    """Repair a few unambiguous planner-shape mistakes before validation."""
    if decision.get("mode") != "tool" or not isinstance(decision.get("args"), dict):
        return
    args = decision["args"]
    prep = args.get("prep")
    if isinstance(prep, dict) and "filter" in prep and "filters" not in args:
        args["filters"] = prep.pop("filter")
    if isinstance(prep, dict) and "join" in prep and "join" not in args:
        args["join"] = prep.pop("join")
    if args.get("limit") is None:
        args.pop("limit", None)

    match = re.search(r"\b(\d{1,4})\s*ngay\s*gan\s*nhat\b", _fold_for_match(question))
    if match and ("period" in args or decision.get("tool") in {"aggregate", "rank", "revenue_clean"}):
        args["period"] = {
            "kind": "last_n_days",
            "n": int(match.group(1)),
            "as_of_date": as_of_date,
        }

    folded_question = _fold_for_match(question)
    quarter_match = re.search(r"\bquy\s*([1-4])\s*(?:nam\s*)?(\d{4})\b", folded_question)
    if quarter_match and decision.get("tool") in {"aggregate", "rank", "revenue_clean"}:
        args["period"] = {
            "kind": "quarter",
            "quarter": int(quarter_match.group(1)),
            "year": int(quarter_match.group(2)),
            "as_of_date": as_of_date,
        }

    trend_months = [
        (int(month), int(year))
        for month, year in re.findall(r"\b(\d{1,2})\s*/\s*(\d{4})\b", folded_question)
        if 1 <= int(month) <= 12
    ]
    asks_trend = "tang lien tuc" in folded_question or "giam lien tuc" in folded_question
    if decision.get("tool") == "revenue_clean" and asks_trend and len(trend_months) >= 3:
        args["mode"] = "list"
        args["metric_mode"] = "revenue"
        args["variants"] = [
            {
                "period": {
                    "from": f"{year:04d}-{month:02d}-01",
                    "to": f"{year:04d}-{month:02d}-{calendar_module.monthrange(year, month)[1]:02d}",
                },
            }
            for month, year in trend_months[:6]
        ]
    variants = args.get("variants")
    asks_period_extreme = (
        len(variants) > 2 if isinstance(variants, list) else False
    ) and any(phrase in folded_question for phrase in (
        "thang nao", "ky nao", "quy nao", "nhieu tien nhat", "cao nhat", "thap nhat",
    ))
    if decision.get("tool") in {"compare", "ratio"} and asks_period_extreme:
        decision["tool"] = "aggregate"
        args.pop("mode", None)
        args["variant_output"] = (
            "min_period" if any(phrase in folded_question for phrase in ("it nhat", "thap nhat"))
            else "max_period"
        )

    threshold_match = re.search(r"\bit nhat\s*(\d+)\s*(?:don|hoa don)\b", folded_question)
    if (decision.get("tool") == "aggregate" and threshold_match and args.get("group_by")
            and isinstance(args.get("metric"), dict) and args["metric"].get("op") == "count_distinct"
            and any(phrase in folded_question for phrase in ("co may nguoi", "bao nhieu nguoi", "co bao nhieu khach"))):
        args["having"] = {"op": "gte", "value": int(threshold_match.group(1))}
        args["group_result"] = "count"
    if (decision.get("tool") == "revenue_clean" and "ca chieu" in folded_question
            and "ca sang" in folded_question and ("phan tram" in folded_question or "%" in question)):
        args["mode"] = "compare_percent"
        args["metric_mode"] = "order_count"
        args["variants"] = [
            {"shift": {"kind": "afternoon"}},
            {"shift": {"kind": "morning"}},
        ]
    _compile_schema_plan(decision, question, as_of_date, store)

_TOOL_GUIDE = build_tool_guide()


def _smart_readme(text: str, max_chars: int = 2800) -> str:
    """Preserve the critical `## Quy ước` section at the end of shop READMEs even when compacting."""
    if len(text) <= max_chars:
        return text
    marker = "## Quy ước"
    if marker in text:
        head, tail = text.split(marker, 1)
        tail_block = marker + tail
        budget_head = max(300, max_chars - len(tail_block) - 40)
        return head[:budget_head].rstrip() + "\n...[rút gọn mô tả cột]...\n\n" + tail_block
    return text[:max_chars]


def _format_tool_trace_fields(attempts: list[dict[str, Any]]) -> tuple[str | None, str, str]:
    """Build Docker Guideline §3.3 compliant (thinking, code, output) from multi-step tool attempts."""
    thinkings: list[str] = []
    codes: list[str] = []
    outputs: list[str] = []
    for item in attempts:
        turn = item.get("turn", 0)
        th = item.get("thinking")
        if th:
            thinkings.append(f"[Turn {turn}] {th}")
        dec = item.get("decision")
        if isinstance(dec, dict) and dec.get("mode") == "tool":
            tool_name = dec.get("tool", "unknown")
            args_json = json.dumps(dec.get("args", {}), ensure_ascii=False)
            codes.append(f"[Step {turn}] src.data.query_tools::{tool_name}({args_json})")
        if "result" in item:
            res_json = json.dumps(item["result"], ensure_ascii=False, default=str)
            outputs.append(f"[Step {turn}] {res_json}")
        elif "tool_error" in item:
            outputs.append(f"[Step {turn} ERROR] {item['tool_error']}")
    thinking_str = "\n".join(thinkings) if thinkings else None
    code_str = "\n".join(codes) if codes else "src.agents.tool_agent::solve_question_tool_first"
    output_str = "\n".join(outputs) if outputs else ""
    return thinking_str, code_str, output_str


def _parse_decision(text: str) -> dict[str, Any] | None:
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and value.get("mode") in {"tool", "final", "python"}:
            return value
    return None


def _numeric_tool_values(value: Any) -> list[int | float]:
    """Collect numeric values from a tool's value, including named result fields."""
    if isinstance(value, bool):
        return []
    if isinstance(value, (int, float)):
        return [value]
    if isinstance(value, dict):
        return [number for item in value.values() for number in _numeric_tool_values(item)]
    if isinstance(value, list):
        return [number for item in value for number in _numeric_tool_values(item)]
    return []


_DECISION_JSON_SCHEMA: dict[str, Any] = decision_json_schema()


async def _call_llm(
    llm_client: Any,
    messages: list[dict[str, Any]],
    *,
    use_guided_json: bool = True,
    max_tokens: int = 512,
    temperature: float = 0.0,
    seed: int = 42,
) -> dict[str, Any]:
    """Call LLM client with optional guided JSON schema, with graceful fallback."""
    if use_guided_json and getattr(llm_client, "supports_guided_json", True):
        try:
            return await llm_client.chat_completion(
                messages,
                guided_json=_DECISION_JSON_SCHEMA,
                max_completion_tokens=max_tokens,
                temperature=temperature,
                seed=seed,
            )
        except TypeError:
            pass
        except QuestionBudgetExceeded:
            raise
        except (LocalVLLMContextLengthError, LocalVLLMUnavailableError):
            raise
        except Exception as exc:
            logger.warning("LLM guided_json call failed (%s); falling back to unconstrained decoding", exc)
    try:
        return await llm_client.chat_completion(
            messages, max_completion_tokens=max_tokens, temperature=temperature, seed=seed,
        )
    except TypeError:
        return await llm_client.chat_completion(messages)


_FEW_SHOT_ROUTER = FewShotRouter()


async def solve_question_tool_first(
    question_item: dict[str, Any],
    *,
    biz_meta: dict[str, Any],
    rulebook: ParsedRulebook,
    calendar: CalendarResolver,
    calendar_csv_path: str,
    llm_client: Any,
    config: Any,
    trace_path: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Use validated local queries for common questions; retain Python for gaps."""
    started = time.perf_counter()
    budget = llm_client.budget if isinstance(llm_client, BudgetedClient) else QuestionBudget(
        config.max_question_steps, config.max_model_calls, config.question_timeout_sec,
    )
    if not isinstance(llm_client, BudgetedClient):
        llm_client = BudgetedClient(llm_client, budget)
    qid = question_item["id"]
    question = question_item["question"]
    normalized_q = normalize_vietnamese_query(question)
    context = calendar.resolve_as_of(question_item["as_of_date"])
    relevant_rules = rulebook.render_for_context(
        biz_meta.get("prompt_readme", "") + "\n" + biz_meta.get("columns_directory", ""),
        f"{question}\n{normalized_q}",
        max_chars=3200,
    )
    exemplars_md = _FEW_SHOT_ROUTER.render_prompt_section(f"{question} {normalized_q}", top_k=2)
    system_parts = [_TOOL_GUIDE]
    if exemplars_md:
        system_parts.append(exemplars_md)
    if relevant_rules:
        system_parts.append("## RULEBOOK LIÊN QUAN\n" + relevant_rules)
    system = "\n\n".join(system_parts)

    readme_full = _smart_readme(biz_meta.get("prompt_readme", ""), max_chars=1600)
    cols_dir = biz_meta.get("columns_directory", "")
    if len(cols_dir) > 9000:
        cols_dir = cols_dir[:9000].rsplit("\n", 1)[0] + "\n...[danh mục còn lại: gọi catalog để xem]"
    schema_digest = biz_meta.get("schema_digest", "")[:600]
    date_ctx_str = json.dumps(context, ensure_ascii=False)[:500]

    q_section = f"CÂU HỎI GỐC: {question}\nCÂU HỎI ĐÃ CHUẨN HÓA: {normalized_q}" if normalized_q != question else f"CÂU HỎI: {question}"
    user = (
        f"CỬA HÀNG: {question_item['business_id']}\n"
        f"README: {readme_full}\n"
        f"DANH MỤC BẢNG & CỘT CHÍNH XÁC:\n{cols_dir}\n"
        f"MẪU GIÁ TRỊ:\n{schema_digest}\n"
        f"{q_section}\nAS_OF_DATE: {question_item['as_of_date']}\n"
        f"DATE_CONTEXT: {date_ctx_str}\n"
        "Hãy trả JSON kế hoạch tool đầu tiên; nếu phép tính phức tạp hơn tool cho phép, chọn mode=python."
    )

    # Prefer the complete column directory on the packaged 16k-context SLM.
    # The competition SLM exposes an 8192-token context. Preserve headroom for
    # tool feedback and a second decision turn.
    prompt_char_budget = 15000 if config.llm_backend in {"local_vllm", "vllm"} else 11000
    total_prompt_chars = len(system) + len(user)
    if total_prompt_chars > prompt_char_budget:
        excess = total_prompt_chars - prompt_char_budget
        if len(relevant_rules) > 1200:
            cut = min(len(relevant_rules) - 1200, excess)
            relevant_rules = relevant_rules[:-cut].rsplit("\n", 1)[0]
            system_parts[-1] = "## RULEBOOK LIÊN QUAN\n" + relevant_rules
            system = "\n\n".join(system_parts)
            total_prompt_chars = len(system) + len(user)
            excess = max(0, total_prompt_chars - prompt_char_budget)
        if excess > 0:
            readme_full = _smart_readme(readme_full, max_chars=max(500, len(readme_full) - excess))
            user = (
                f"CỬA HÀNG: {question_item['business_id']}\n"
                f"README: {readme_full}\n"
                f"DANH MỤC BẢNG & CỘT CHÍNH XÁC:\n{cols_dir}\n"
                f"MẪU GIÁ TRỊ:\n{schema_digest}\n"
                f"{q_section}\nAS_OF_DATE: {question_item['as_of_date']}\n"
                f"DATE_CONTEXT: {date_ctx_str}\n"
                "Hãy trả JSON kế hoạch tool đầu tiên; nếu phép tính phức tạp hơn tool cho phép, chọn mode=python."
            )

    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    store = BusinessStore(biz_meta)
    attempts: list[dict[str, Any]] = []
    last_result: dict[str, Any] | None = None
    errors = 0

    def save_tool_progress() -> None:
        if trace_path is None:
            return
        progress = {
            "id": qid, "business_id": question_item["business_id"],
            "question": question, "status": "in_progress", "agent_mode": "tools",
            "initial_prompt": {"system": system, "user": user},
            "tool_attempts": attempts,
        }
        trace_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    if (budget.remaining_steps and budget.model_calls < budget.max_model_calls
            and budget.remaining_time > 0 and hasattr(llm_client, "start_conversation")):
        await llm_client.start_conversation()
    for turn in range(1, 5):
        try:
            budget.consume_step()
        except QuestionBudgetExceeded:
            break
        try:
            response = await _call_llm(llm_client, messages, temperature=config.temperature, seed=config.seed)
        except QuestionBudgetExceeded as exc:
            attempts.append({"turn": turn, "tool_error": str(exc)})
            break
        except LocalVLLMUnavailableError:
            raise
        except Exception as exc:
            logger.warning("%s turn %d: LLM call failed (%s); retrying once with compact prompt", qid, turn, exc)
            compact_readme = _smart_readme(biz_meta.get("prompt_readme", ""), max_chars=800)
            compact_user = (
                f"CỬA HÀNG: {question_item['business_id']}\n"
                f"README: {compact_readme}\n"
                f"DANH MỤC BẢNG & CỘT CHÍNH XÁC:\n{cols_dir[:1600]}\n"
                f"MẪU GIÁ TRỊ:\n{biz_meta.get('schema_digest', '')[:400]}\n"
                f"{q_section}\nAS_OF_DATE: {question_item['as_of_date']}\n"
                "Hãy trả JSON kế hoạch tool hoặc mode=final."
            )
            messages = [{"role": "system", "content": _TOOL_GUIDE}, {"role": "user", "content": compact_user}]
            try:
                response = await _call_llm(llm_client, messages, temperature=config.temperature, seed=config.seed)
            except QuestionBudgetExceeded as exc2:
                attempts.append({"turn": turn, "tool_error": str(exc2)})
                break
            except LocalVLLMUnavailableError:
                raise
            except Exception as exc2:
                logger.error("%s turn %d: compact retry also failed (%s); failing safe to abstain", qid, turn, exc2)
                attempts.append({"turn": turn, "tool_error": f"LLM timeout/overflow: {exc2}"})
                if getattr(config, "llm_backend", "") == "chatgpt_web":
                    raise
                pred = sanitize_submission_record(qid, {"type": "abstain"}, question)
                elapsed_sec = round(time.perf_counter() - started, 3)
                thinking_str, code_str, output_str = _format_tool_trace_fields(attempts)
                ans_obj = {k: v for k, v in pred.items() if k != "id"}
                trace = {
                    "id": qid, "answer": ans_obj, "elapsed_ms": int(round(elapsed_sec * 1000)),
                    "thinking": thinking_str, "code": code_str, "output": output_str,
                    "business_id": question_item["business_id"], "question": question,
                    "status": "abstained_on_error", "agent_mode": "tools", "tool_attempts": attempts,
                    "initial_prompt": {"system": system, "user": user},
                    "final_answer": pred, "turns_used": turn, "elapsed_time": elapsed_sec,
                    "question_budget": budget.summary(),
                }
                return pred, trace

        decision = _parse_decision(response["content"])
        attempts.append({
            "turn": turn,
            "decision": decision,
            "raw_response": response["content"],
            "thinking": response.get("thinking") or response.get("reasoning_content"),
        })
        save_tool_progress()
        if decision is None:
            logger.warning("%s: no valid tool plan; using Python fallback", qid)
            break
        mode = decision["mode"]
        if mode == "python":
            break
        if mode == "final":
            tool_results = [a.get("result") for a in attempts if isinstance(a.get("result"), dict)]
            if not tool_results and last_result is None:
                logger.warning("%s: model answered without tool evidence; using fallback", qid)
                break
            raw = {k: v for k, v in decision.items() if k in {"type", "answer", "reason"}}
            pred = sanitize_submission_record(qid, raw, question)
            scalar = last_result.get("value") if last_result else None

            numeric_scalars = [
                number for result in tool_results
                for number in _numeric_tool_values(result.get("value"))
            ]

            if pred.get("type") in {"number", "percent"}:
                answer_value = pred.get("answer")
                if not numeric_scalars:
                    logger.warning("%s: numeric answer has no aggregate evidence; using fallback", qid)
                    break
                if not isinstance(answer_value, (int, float)):
                    logger.warning("%s: final answer is not a number; using fallback", qid)
                    break

            if pred.get("type") in {"string", "list"} and isinstance(scalar, list):
                candidates = set()
                for item in scalar:
                    if isinstance(item, dict):
                        if isinstance(item.get("value"), str):
                            candidates.add(item["value"].strip().lower())
                        for v in (item.get("group") or {}).values():
                            if v is not None:
                                candidates.add(str(v).strip().lower())
                    elif isinstance(item, str):
                        candidates.add(item.strip().lower())
                answers = pred.get("answer") if isinstance(pred.get("answer"), list) else [pred.get("answer")]
                if candidates:
                    norm_answers = [str(a).strip().lower() for a in answers if a is not None]
                    matched = all(
                        any(a == c or a in c or c in a for c in candidates)
                        for a in norm_answers
                    )
                    if not matched:
                        logger.warning("%s: answer name absent from tool candidates; using fallback", qid)
                        break
            if pred.get("type") == "string" and isinstance(scalar, str):
                answer_text = str(pred.get("answer") or "").strip().casefold()
                scalar_text = scalar.strip().casefold()
                if answer_text != scalar_text:
                    logger.warning("%s: replacing string answer with exact tool scalar", qid)
                    pred["answer"] = scalar
            # Verifier / Abstention Gatekeeper check
            v_res = verify_decision(qid, pred, question, normalized_q, last_result, attempts)
            pred = v_res.final_pred
            if not v_res.is_safe:
                attempts[-1]["verifier_action"] = f"Abstained by Verifier Gatekeeper: {v_res.reason}"

            elapsed_sec = round(time.perf_counter() - started, 3)
            thinking_str, code_str, output_str = _format_tool_trace_fields(attempts)
            ans_obj = {k: v for k, v in pred.items() if k != "id"}
            trace = {
                "id": qid, "answer": ans_obj, "elapsed_ms": int(round(elapsed_sec * 1000)),
                "thinking": thinking_str, "code": code_str, "output": output_str,
                "business_id": question_item["business_id"], "question": question,
                "status": "complete", "agent_mode": "tools", "tool_attempts": attempts,
                "initial_prompt": {"system": system, "user": user},
                "final_answer": pred, "turns_used": turn,
                "elapsed_time": elapsed_sec,
                "question_budget": budget.summary(),
            }
            return pred, trace
        try:
            _repair_common_tool_args(decision, question, question_item["as_of_date"], store)
            _bind_as_of(decision, question_item["as_of_date"])
            result = await asyncio.to_thread(execute_tool, store, decision)
            budget.require_time()
            last_result = result
            attempts[-1]["result"] = result
            errors = 0
            val = result.get("value")
            is_zero = (val == 0 or val == [] or val is None)
            has_activity = any(k in normalized_q.lower() for k in ("hôm nay", "hôm qua", "tháng", "năm", "quý", "tuần", "đơn", "doanh thu", "khách", "bán", "tiền"))
            zero_warning = ""
            if is_zero and has_activity and result.get("suggested_type") != "unanswerable":
                zero_warning = (
                    "\n\n⚠️ CẢNH BÁO PHẢN XẠ (Zero-Result Check): Kết quả vừa truy vấn trả về 0 dòng hoặc giá trị 0. "
                    "Hãy kiểm tra lại: Cửa hàng có thực sự bằng 0 trong thực tế hay do bộ lọc ngày tháng quá chặt / lệch định dạng (YYYY-MM-DD vs DD/MM/YYYY) hoặc nhầm trạng thái? "
                    "Nếu nghi ngờ kết quả 0 là do sai lệch định dạng cột, hãy thử gọi lại tool với tên cột khác hoặc nới lỏng bộ lọc trước khi chốt đáp án final!"
                )
            feedback = (
                "KẾT QUẢ TOOL (đã chạy trên DB cục bộ):\n"
                + json.dumps(result, ensure_ascii=False, default=str)[:1800]
                + zero_warning
                + "\nNếu kết quả đủ, trả đúng một JSON mode=final theo rulebook. "
                  "Đối với số đơn/tiền/phần trăm, dùng chính xác giá trị tool; không tự tính lại. "
                  "Nếu thiếu bằng chứng, yêu cầu tool khác hoặc mode=python."
            )
        except QuestionBudgetExceeded as exc:
            attempts[-1]["tool_error"] = str(exc)
            break
        except Exception as exc:
            attempts[-1]["tool_error"] = str(exc)
            save_tool_progress()
            logger.warning("%s: tool plan failed: %s", qid, exc)
            errors += 1
            if errors >= 2:
                logger.info("%s: two invalid tool plans; using Python fallback", qid)
                break
            feedback = f"Tool không chạy được: {exc}. Sửa kế hoạch với đúng tên bảng/cột hoặc chọn mode=python."
        messages.append({"role": "assistant", "content": response["content"]})
        messages.append({"role": "user", "content": feedback})
        attempts[-1]["feedback"] = feedback
        save_tool_progress()

    python_config = dataclasses.replace(config, max_turns=2) if config.max_turns > 2 else config
    pred, trace = await solve_question(
        question_item,
        biz_meta=biz_meta,
        rulebook=rulebook,
        calendar=calendar,
        calendar_csv_path=calendar_csv_path,
        llm_client=llm_client,
        config=python_config,
        trace_path=trace_path,
        question_budget=budget,
    )
    # Verifier / Abstention Gatekeeper check on fallback prediction
    v_res = verify_decision(qid, pred, question, normalized_q, last_result, attempts)
    pred = v_res.final_pred
    trace["final_answer"] = pred
    trace["answer"] = {k: v for k, v in pred.items() if k != "id"}
    if not v_res.is_safe:
        trace["status"] = f"abstained_by_verifier: {v_res.reason}"

    t_think, t_code, t_out = _format_tool_trace_fields(attempts)
    if attempts:
        trace["code"] = (t_code + "\n\n" + (trace.get("code") or "")).strip()
        trace["output"] = (t_out + "\n\n" + (trace.get("output") or "")).strip()
        if t_think and not trace.get("thinking"):
            trace["thinking"] = t_think
    trace["elapsed_ms"] = int(round((time.perf_counter() - started) * 1000))
    trace["agent_mode"] = "tools_then_python"
    trace["tool_attempts"] = attempts
    trace["tool_initial_prompt"] = {"system": system, "user": user}
    trace["question_budget"] = budget.summary()
    return pred, trace
