"""Tool-first ChatGPT Web agent with the existing Python sandbox as fallback."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from pathlib import Path
from typing import Any

from src.agents.agent import solve_question
from src.data.data_store import BusinessStore
from src.data.query_tools import ToolPlanError, execute_tool
from src.domain.rulebook import CalendarResolver, ParsedRulebook
from src.domain.sanitizer import sanitize_submission_record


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
Bạn lập kế hoạch truy vấn dữ liệu DataMate. Chỉ trả một đối tượng JSON, không viết Python ở bước đầu.
Các dạng phản hồi:
- {"mode":"tool","tool":"aggregate|compare|ratio|values|lookup|resolve_entity|resolve_period|convert_units|balance|rank|debt_flow|revenue_clean","args":{...}}
- {"mode":"final","type":"number|percent|string|date|boolean|list|table|unanswerable|abstain","answer":...}
- {"mode":"python","reason":"tool hiện có không biểu diễn được phép tính"}

Quy cách args cho aggregate:
{"tables":["tên bảng chính xác"],"prep":{"ffill_group_by":"cột mã đơn", "ffill":["cột ngày","cột trạng thái"],"dedupe_exact":true},
 "join":{"table":"bảng danh mục","left_on":"tên hàng","right_on":"tên hàng","columns":["nhóm"]},
 "filters":[{"column":"tên cột","op":"eq|neq|in|contains|not_contains|gt|gte|lt|lte|is_null|not_null|shift","value":"giá trị"}],
 "period":{"column":"cột ngày","from":"YYYY-MM-DD","to":"YYYY-MM-DD"},
 "shift":{"column":"cột giờ/thời gian tạo","kind":"morning|afternoon"},
 "metric":{"op":"sum|count_rows|count_distinct|avg|min|max|sum_product|sum_difference","column":"cột số","number_kind":"money|qty|plain","round_decimals":0},
 "group_by":["cột nhóm"],"sort":"desc","limit":10}
Chỉ đưa các khóa cần thiết. `sum_product`/`sum_difference` dùng metric.columns gồm đúng 2 cột.
`shift` lọc theo khung giờ: `morning` (ca sáng 06:00–13:59), `afternoon` (ca chiều 14:00–21:59).
`join` nhận một object như trên hoặc danh sách tối đa 3 object nối theo thứ tự. Cột lấy từ bảng phải có khóa nối duy nhất; sau mỗi join, cột trong `columns` được đặt tên `dim__TênCột` và có thể dùng ở filters/period/metric hoặc left_on của join tiếp theo. Ví dụ: chi_tiet_don join don_hang theo MaHoaDon (columns: ["NgayLap","TinhTrang"]), rồi join thong_tin_thuoc theo MaHangHoa (columns: ["BanTheoDon"]); lọc dim__TinhTrang, dim__BanTheoDon, period.column=dim__NgayLap, sum TriGia. Nếu khóa bảng phải không duy nhất, chuyển Python.
`compare` và `ratio` dùng cùng args cơ bản + `variants` gồm đúng 2 object, mỗi object có thể thay period/shift và thêm filters vào bộ lọc chung.
`compare` dùng mode "difference" hoặc "percent_change". `ratio` trả phần trăm tử số/mẫu số.
`values` cần args.column để xem giá trị phân biệt; `lookup` cần args.columns để xem vài dòng.
`resolve_entity` cần args.tables, column, query và trả tên có trong DB cùng điểm tương đồng; không tự chọn khi nhiều tên gần giống.
`resolve_period` nhận args.kind (`today`, `yesterday`, `this_week`, `last_week`, `this_month`, `previous_month`, `previous_month_same_days`, `ytd`, `as_of`, `last_n_days`, `month`, `quarter`, `year`) và as_of_date.
Trong args.period của mọi truy vấn cũng dùng được kind + as_of_date thay cho from/to.
`convert_units` dùng args cơ bản + quantity_column, factor_column; factor thường là cột `dim__...` sau join danh mục quy đổi.
`balance` dùng args.terms gồm 2–5 phần tử {"sign":1 hoặc -1,"query":{args đầy đủ của aggregate}}, cộng số dương và trừ số âm để tính tồn/nợ/lãi từ nhiều bảng.
`revenue_clean` dùng cho câu hỏi doanh thu, số đơn hợp lệ, giá trị trung bình đơn, tỉ lệ huỷ đơn, ngày doanh thu cao/thấp nhất, đếm số ngày đạt ngưỡng, liệt kê nhiều kỳ/kênh, hoặc so sánh 2 kỳ:
{"tables":["..."],"order_id_col":"cột mã đơn","date_col":"cột ngày đặt","amount_col":"cột thành tiền/tổng tiền",
 "status_col":"cột trạng thái","return_table":"bảng trả hàng riêng nếu có",
 "filters":[...],"period":{"from":"YYYY-MM-DD","to":"YYYY-MM-DD"},"shift":{"column":"...","kind":"morning|afternoon"},
 "threshold":10000000,
 "variants":[{"period":{...}},{"period":{...}}],
 "mode":"revenue|order_count|avg_order_value|cancel_rate|compare_percent|compare_diff|peak_day|lowest_day|count_days_gte|count_days_gt|list"}
Tự động loại dòng subtotal, ffill theo mã đơn, khử dòng trùng hệt (§8), bỏ cả đơn huỷ/trả hàng (kể cả dòng số lượng âm xuyên tháng §1).
`rank` dùng để xếp hạng Top K khách hàng, món bán chạy, nhân viên:
{"tables":["..."],"prep":{...},"join":{...},"filters":[...],"period":{...},"shift":{...},
 "entity_col":"tên cột đối tượng (VD: Tên hàng, Khách hàng, Thợ)","code_col":"cột mã đối tượng nếu có",
 "entity_type":"customer|item|staff|general",
 "metric":{"op":"sum|count_distinct|count_rows","column":"cột số đo","number_kind":"money|qty|plain"},
 "k":5,"sort":"desc",
 "output_format":"list|table","table_columns":["khach_hang","so_tien_no"]}
Tự động gom các biến thể tên lệch hoa/thường, thừa khoảng trắng, gõ thiếu dấu tiếng Việt (§3, §8); tự loại Khách lẻ/vãng lai khi entity_type=customer; tự loại Phí phục vụ khi entity_type=item.
`debt_flow` dùng cho câu hỏi công nợ phát sinh trong kỳ hoặc dư nợ tích lũy tính đến ngày mốc:
{"order_table":"bảng đơn hàng","payment_table":"bảng sổ quỹ/thanh toán",
 "order_id_col":"mã đơn ở bảng đơn","payment_order_id_col":"mã đơn ở bảng quỹ",
 "order_date_col":"ngày đặt đơn","payment_date_col":"ngày thu tiền",
 "order_total_col":"tổng tiền đơn","payment_amount_col":"số tiền thu",
 "payment_method_col":"cột hình thức thanh toán","status_col":"cột trạng thái",
 "customer_col":"cột mã hoặc tên khách hàng","customer_name_col":"cột tên khách hàng nếu tách riêng","customer_filter":"tên khách cần tính",
 "period":{"from":"YYYY-MM-DD","to":"YYYY-MM-DD"},"cutoff_date":"YYYY-MM-DD","k":3,
 "output_format":"table|list","table_columns":["khach_hang","so_tien_no"],
 "mode":"both|debt_added|repayment|total_outstanding|debtor_count|outstanding_top_k"}
Tự tính chuẩn Rulebook §4: mode=both trả [nợ_thêm, trả_được]; mode=total_outstanding trả tổng dư nợ chưa thu đến cutoff_date; mode=debtor_count trả số khách hàng có mã/tên còn nợ; mode=outstanding_top_k trả Top K khách nợ nhiều nhất.
Sau kết quả tool, hãy xuất mode=final nếu dữ liệu đủ. Nếu cần truy vấn tiếp, xuất mode=tool.

Quy tắc bắt buộc:
- Chỉ dùng tên bảng/cột có trong danh mục. Không tạo SQL hay tên cột tưởng tượng.
- Đơn nhiều dòng: ffill trong từng bảng theo mã đơn trước khi gộp; dedupe_exact chỉ khi rulebook yêu cầu.
- Áp trạng thái huỷ/trả, ngày đặt/ngày thu, đơn vị, khoảng ngày đúng theo rulebook. Nếu join không chắc chắn hoặc tool không biểu diễn được quy tắc, chọn mode=python.
- Nếu khoảng hỏi hoàn toàn ngoài dữ liệu, không trả 0; cần chứng cứ rồi mới trả unanswerable.
- Không trả mode=final trước khi đã có kết quả tool.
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
    context = calendar.resolve_as_of(question_item["as_of_date"])
    relevant_rules = rulebook.render_for_context(
        biz_meta.get("prompt_readme", "") + "\n" + biz_meta.get("columns_directory", ""),
        question,
        max_chars=5000,
    )
    system = _TOOL_GUIDE + "\n## RULEBOOK LIÊN QUAN\n" + relevant_rules
    readme_full = _smart_readme(biz_meta.get("prompt_readme", ""), max_chars=2800)
    user = (
        f"CỬA HÀNG: {question_item['business_id']}\n"
        f"README: {readme_full}\n"
        f"DANH MỤC BẢNG & CỘT CHÍNH XÁC:\n{biz_meta.get('columns_directory', '')}\n"
        f"MẪU GIÁ TRỊ:\n{biz_meta.get('schema_digest', '')[:1600]}\n"
        f"CÂU HỎI: {question}\nAS_OF_DATE: {question_item['as_of_date']}\n"
        f"DATE_CONTEXT: {json.dumps(context, ensure_ascii=False)[:1500]}\n"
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
            response = await llm_client.chat_completion(messages)
        except Exception as exc:
            logger.warning("%s turn %d: LLM call failed (%s); retrying once with compact prompt", qid, turn, exc)
            compact_readme = _smart_readme(biz_meta.get("prompt_readme", ""), max_chars=900)
            compact_user = (
                f"CỬA HÀNG: {question_item['business_id']}\n"
                f"README: {compact_readme}\n"
                f"DANH MỤC BẢNG & CỘT CHÍNH XÁC:\n{biz_meta.get('columns_directory', '')}\n"
                f"MẪU GIÁ TRỊ:\n{biz_meta.get('schema_digest', '')[:500]}\n"
                f"CÂU HỎI: {question}\nAS_OF_DATE: {question_item['as_of_date']}\n"
                "Hãy trả JSON kế hoạch tool hoặc mode=final."
            )
            messages[1] = {"role": "user", "content": compact_user}
            try:
                response = await llm_client.chat_completion(messages)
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
            if last_result is None:
                logger.warning("%s: model answered without tool evidence; using fallback", qid)
                break
            raw = {k: v for k, v in decision.items() if k in {"type", "answer", "reason"}}
            pred = sanitize_submission_record(qid, raw, question)
            scalar = last_result.get("value")
            if pred.get("type") in {"number", "percent"} and not isinstance(scalar, (int, float)):
                logger.warning("%s: numeric answer has no aggregate evidence; using fallback", qid)
                break
            if isinstance(scalar, (int, float)) and pred.get("type") in {"number", "percent"}:
                answer_value = pred.get("answer")
                if not isinstance(answer_value, (int, float)) or abs(float(answer_value) - float(scalar)) > 1e-6:
                    logger.warning("%s: final number differs from tool result; using fallback", qid)
                    break
            if pred.get("type") in {"string", "list"} and isinstance(scalar, list):
                candidates = set()
                for item in scalar:
                    if isinstance(item, dict):
                        if isinstance(item.get("value"), str):
                            candidates.add(item["value"])
                        candidates.update(str(v) for v in (item.get("group") or {}).values() if v is not None)
                answers = pred.get("answer") if isinstance(pred.get("answer"), list) else [pred.get("answer")]
                if candidates and any(str(answer) not in candidates for answer in answers):
                    logger.warning("%s: answer name absent from tool candidates; using fallback", qid)
                    break
            if pred["type"] == "unanswerable" and last_result.get("suggested_type") != "unanswerable":
                logger.warning("%s: unanswerable without tool evidence; using fallback", qid)
                break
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
            feedback = (
                "KẾT QUẢ TOOL (đã chạy trên DB cục bộ):\n"
                + json.dumps(result, ensure_ascii=False, default=str)[:9000]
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

    pred, trace = await solve_question(
        question_item,
        biz_meta=biz_meta,
        rulebook=rulebook,
        calendar=calendar,
        calendar_csv_path=calendar_csv_path,
        llm_client=llm_client,
        config=config,
        trace_path=trace_path,
    )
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
