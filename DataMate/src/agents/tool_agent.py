"""Tool-first ChatGPT Web agent with the existing Python sandbox as fallback."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
import re
import time
from pathlib import Path
from typing import Any

from src.agents.agent import solve_question
from src.data.data_store import BusinessStore
from src.data.query_tools import ToolPlanError, execute_tool
from src.domain.few_shot_router import FewShotRouter
from src.domain.query_normalizer import normalize_vietnamese_query
from src.domain.rulebook import CalendarResolver, ParsedRulebook
from src.domain.sanitizer import sanitize_submission_record
from src.domain.verifier import verify_decision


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

_TOOL_GUIDE = """\
Bạn lập kế hoạch truy vấn dữ liệu DataMate. Trả đúng một đối tượng JSON:
- {"mode":"tool","tool":"aggregate|compare|ratio|values|lookup|resolve_entity|resolve_period|convert_units|balance|rank|debt_flow|lot_inventory_as_of|phone_debt_as_of|revenue_clean","args":{...}}
- {"mode":"final","type":"number|percent|string|date|boolean|list|table|unanswerable|abstain","answer":...}
- {"mode":"python","reason":"tool hiện có không biểu diễn được phép tính"}

Cấu trúc args các tool chính:
- `aggregate`: {"tables":["..."],"prep":{"ffill_group_by":"mã_đơn","ffill":["ngày","trạng_thái"],"dedupe_exact":true},"join":{"table":"...","left_on":"...","right_on":"...","columns":["..."]},"filters":[{"column":"...","op":"eq|neq|in|contains|not_contains|gt|gte|lt|lte|is_null|not_null","value":...}],"period":{"column":"...","from":"YYYY-MM-DD","to":"YYYY-MM-DD"|kind:"today|yesterday|this_week|last_week|this_month|previous_month|ytd","as_of_date":"..."},"shift":{"column":"...","kind":"morning|afternoon"},"metric":{"op":"sum|count_rows|count_distinct|avg|min|max|sum_product|sum_difference","column":"...","number_kind":"money|qty|plain"},"group_by":["..."],"sort":"desc","limit":10}
- `compare` & `ratio`: args như aggregate + "variants":[{"period":{...}},{"period":{...}}]. mode: "difference"|"percent_change".
- `values`: {"tables":["..."],"column":"..."} | `lookup`: {"tables":["..."],"columns":["..."]}
- `revenue_clean`: {"tables":["..."],"order_id_col":"...","date_col":"...","amount_col":"...","status_col":"...","return_table":"...","filters":[...],"period":{...},"shift":{...},"threshold":...,"variants":[...],"mode":"revenue|order_count|avg_order_value|cancel_rate|compare_percent|compare_diff|peak_day|lowest_day|count_days_gte|list"} (Tự khử trùng, ffill, loại huỷ/trả).
- `rank`: {"tables":["..."],"prep":{...},"join":{...},"filters":[...],"period":{...},"shift":{...},"entity_col":"...","code_col":"...","entity_type":"customer|item|staff|general","metric":{"op":"sum|count_distinct|count_rows","column":"..."},"k":5,"sort":"desc","output_format":"list|table","table_columns":["..."]} (Tự gom biến thể tên, bỏ Khách lẻ/vãng lai khi entity_type=customer; bỏ Phí phục vụ khi entity_type=item).
- `lot_inventory_as_of` (dev_005/dev_006): {"as_of_date":"YYYY-MM-DD","expiry_days":30,"sku":"..."} (expiry_days và sku tuỳ chọn, cost NULL nếu thiếu giá).
- `phone_debt_as_of` (dev_014): {"as_of_date":"YYYY-MM-DD","order_id":"..."} (order_id tuỳ chọn, tính dư nợ và kỳ góp quá hạn).
- `debt_flow`: {"order_table":"...","payment_table":"...","order_id_col":"...","payment_order_id_col":"...","order_date_col":"...","payment_date_col":"...","order_total_col":"...","payment_amount_col":"...","payment_method_col":"...","status_col":"...","customer_col":"...","customer_name_col":"...","customer_filter":"...","period":{...},"cutoff_date":"...","k":3,"output_format":"table|list","table_columns":["khach_hang","so_tien_no"],"mode":"both|debt_added|repayment|total_outstanding|debtor_count|outstanding_top_k"}

Quy tắc bắt buộc:
1. BÁN CHẠY NHẤT / BÁN NHIỀU NHẤT (Rulebook §3): Xếp theo SỐ LƯỢNG (cột 'Quy ra ĐV lẻ', 'so_luong', 'Số lượng sản phẩm'), TUYỆT ĐỐI KHÔNG xếp theo Doanh thu / Thành tiền trừ khi hỏi rõ 'doanh thu cao nhất'.
2. BẢNG CÔNG NỢ / TOP KHÁCH NỢ: Cột 1 LUÔN LẤY TÊN KHÁCH HÀNG (từ cột Tên/Đối tác/Bên mua), chỉ dùng mã khách nếu hoàn toàn không có cột tên.
3. ĐƠN GIÁ BÌNH QUÂN / GIÁ NHẬP BÌNH QUÂN: Lấy tổng tiền chia tổng số lượng, không lấy sum(Thành tiền).
4. Chỉ dùng tên bảng/cột có trong danh mục. Không bịa đặt.
5. Sau kết quả tool: nếu đủ dữ liệu trả mode=final; nếu thiếu bằng chứng gọi tool khác hoặc mode=python.
"""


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


_DECISION_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "mode": {
            "type": "string",
            "enum": ["tool", "final", "python"]
        },
        "tool": {
            "type": "string",
            "enum": [
                "aggregate", "compare", "ratio", "values", "lookup",
                "resolve_entity", "resolve_period", "convert_units",
                "balance", "rank", "debt_flow", "lot_inventory_as_of", "phone_debt_as_of", "revenue_clean"
            ]
        },
        "args": {
            "type": "object"
        },
        "type": {
            "type": "string",
            "enum": ["number", "percent", "string", "date", "boolean", "list", "table", "unanswerable", "abstain"]
        },
        "answer": {},
        "reason": {
            "type": "string"
        }
    },
    "required": ["mode"]
}


async def _call_llm(
    llm_client: Any,
    messages: list[dict[str, Any]],
    *,
    use_guided_json: bool = True,
    max_tokens: int = 512,
) -> dict[str, Any]:
    """Call LLM client with optional guided JSON schema, with graceful fallback."""
    if use_guided_json:
        try:
            return await llm_client.chat_completion(
                messages,
                guided_json=_DECISION_JSON_SCHEMA,
                max_completion_tokens=max_tokens,
            )
        except TypeError:
            pass
        except Exception as exc:
            logger.warning("LLM guided_json call failed (%s); falling back to unconstrained decoding", exc)
    try:
        return await llm_client.chat_completion(messages, max_completion_tokens=max_tokens)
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
    if len(cols_dir) > 2800:
        cols_dir = cols_dir[:2800].rsplit("\n", 1)[0]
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

    # Hard cap prompt size at 11,000 chars (~6,500 tokens, well below 8,192 limit)
    total_prompt_chars = len(system) + len(user)
    if total_prompt_chars > 11000:
        excess = total_prompt_chars - 11000
        if len(relevant_rules) > 1200:
            cut = min(len(relevant_rules) - 1200, excess)
            relevant_rules = relevant_rules[:-cut].rsplit("\n", 1)[0]
            system_parts[-1] = "## RULEBOOK LIÊN QUAN\n" + relevant_rules
            system = "\n\n".join(system_parts)
            total_prompt_chars = len(system) + len(user)
            excess = max(0, total_prompt_chars - 11000)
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

    await llm_client.start_conversation()
    for turn in range(1, 5):
        try:
            response = await _call_llm(llm_client, messages)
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
                response = await _call_llm(llm_client, messages)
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
                r["value"] for r in tool_results if isinstance(r.get("value"), (int, float))
            ]

            if pred.get("type") in {"number", "percent"}:
                answer_value = pred.get("answer")
                has_numeric_evidence = bool(numeric_scalars) or any(
                    isinstance(r.get("value"), list) and len(r["value"]) > 0 for r in tool_results
                )
                if not has_numeric_evidence and not isinstance(scalar, (int, float)):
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
            }
            return pred, trace
        try:
            _bind_as_of(decision, question_item["as_of_date"])
            result = await asyncio.to_thread(execute_tool, store, decision)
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
                + json.dumps(result, ensure_ascii=False, default=str)[:3000]
                + zero_warning
                + "\nNếu kết quả đủ, trả đúng một JSON mode=final theo rulebook. "
                  "Đối với số đơn/tiền/phần trăm, dùng chính xác giá trị tool; không tự tính lại. "
                  "Nếu thiếu bằng chứng, yêu cầu tool khác hoặc mode=python."
            )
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
    return pred, trace
