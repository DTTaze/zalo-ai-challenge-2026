"""ReAct Python Code-Execution + Self-Verification Agent for DataMate."""

from __future__ import annotations

import json
import logging
import re
import tempfile
import time
from pathlib import Path
from typing import Any

from src.app.config import DataMateConfig
from src.agents.question_budget import BudgetedClient, QuestionBudget, QuestionBudgetExceeded
from src.domain.rulebook import CalendarResolver, ParsedRulebook
from src.runtime.sandbox import execute_python_in_sandbox
from src.domain.sanitizer import VALID_TYPES, sanitize_submission_record

_PYTHON_BLOCK_RE = re.compile(r"```(?:python|py)\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*\n(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)
logger = logging.getLogger("datamate.agent")

_SYSTEM_INSTRUCTIONS = """\
Bạn là **DataMate Agent** phân tích dữ liệu bảng tiếng Việt. Mục tiêu: tối đa **Penalized Accuracy** (+1 đúng, 0 `abstain`, -1 sai).

### SANDBOX PYTHON (BIẾN GIỮ TRẠNG THÁI QUA CÁC LƯỢT TRONG CÙNG CÂU HỎI):
- `TABLES: dict[str, DataFrame]` (các bảng theo danh mục; bản refactor dùng `Nguồn file`, `Nguồn sheet`, `Dòng nguồn` và `Năm nguồn` khi có).
- `COMBINED_TABLES: dict[str, DataFrame]` (gộp các bảng cùng cột; lưu ý: nếu dòng sau của cùng đơn để trống Mã đơn/Ngày/Khách/Trạng thái theo §8, PHẢI `ffill` trên từng `TABLES[k]` trước khi gộp!).
- `SQLITE_PATHS`, `README_TEXT` (toàn văn README shop & quy đổi ĐVT), `AS_OF_DATE`, `DATE_CONTEXT`, `CALENDAR_DF`.
- Hàm sẵn dùng (nhận cả scalar lẫn Series): `to_money`, `parse_money_scalar`, `to_qty`, `parse_qty_scalar`, `to_datetime(s, default_year=None)`, `to_date_str`, `round_vnd`, `round_pct`, `submit_answer(ans_type, answer=None, reason=None)`.

### QUY TRÌNH & KỶ LUẬT TRÁNH BỊ -1:
1. **Lượt 1**: CHỈ viết 1 khối ```python ... ``` dùng ĐÚNG tên cột trong mục `DANH MỤC BẢNG & CỘT`. Trong cùng script, vừa `print()` các kiểm tra cần thiết (`min..max` ngày toàn shop, trạng thái/ghi chú/PTTT/ĐVT liên quan, `README_TEXT`, `ffill` & bỏ dòng trùng hệt §8), vừa tính đáp án cuối. Nếu script đã tính được đáp án chắc chắn, BẮT BUỘC gọi `submit_answer(ans_type, answer)` ở cuối để kết thúc ngay sau khi sandbox xác minh; chỉ bỏ qua `submit_answer` khi thực sự cần xem STDOUT rồi chạy thêm code.
2. **Kiểm tra §7 `unanswerable`**: Chỉ trả `unanswerable` khi `STDOUT` chứng minh shop không có loại dữ liệu câu hỏi cần hoặc kỳ hỏi/kỳ gốc nằm HOÀN TOÀN ngoài `min..max` ngày dữ liệu của shop (KHÔNG trả `0` khi ngoài khoảng ngày; KHÔNG trả `unanswerable` do lỗi code của bạn!).
3. **Định dạng `table` vs `list` (§9)**:
   - Câu hỏi nhiều đối tượng KÈM số đo từng đối tượng (VD: top K khách nợ nhiều nhất kèm số nợ mỗi người) -> BẮT BUỘC `type: "table"` với `{"columns": ["khach_hang", "so_tien_no"], "rows": [[tên_khách, số_tiền], ...]}` (cột đầu ưu tiên **tên** đối tượng từ bảng danh mục/đơn). `list` CHỈ dùng cho mảng 1 chiều (`["SP1", "SP2"]` hoặc `[3, 10]`).
4. **Lượt 2+**: Đọc `STDOUT`. Nếu code lỗi hoặc cần kiểm chứng lại -> viết khối ```python ... ``` mới. Chỉ xuất khối ```json {"type": "...", "answer": ...} ``` khi số liệu đã in rõ trong `STDOUT` (TUYỆT ĐỐI KHÔNG tự bịa số khi code chưa in ra kết quả — nếu chưa tính được chắc chắn -> xuất `{"type": "abstain"}` để được 0 điểm thay vì bị -1!).
"""


def _compact_readme_at_line(text: str, max_chars: int) -> str:
    """Keep README rules complete; never end a prompt halfway through a rule."""
    if len(text) <= max_chars:
        return text
    lines = text.splitlines(keepends=True)
    kept = ""
    for line in lines:
        if len(kept) + len(line) > max_chars:
            break
        kept += line
    return kept.rstrip() + "\n... [xem đầy đủ trong `README_TEXT`]"


def extract_python_code(text: str) -> str | None:
    matches = _PYTHON_BLOCK_RE.findall(text)
    if not matches:
        return None
    return "\n\n".join(m.strip() for m in matches if m.strip())


def extract_final_json(text: str) -> dict[str, Any] | None:
    blocks = _JSON_BLOCK_RE.findall(text)
    candidates = list(reversed(blocks))
    stripped = text.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        candidates.insert(0, stripped)

    # Also support unclosed ```json { ... } at end of completion
    if "{" in text:
        decoder = json.JSONDecoder()
        for m in reversed(list(re.finditer(r"\{", text))):
            try:
                obj, _ = decoder.raw_decode(text[m.start() :])
                if isinstance(obj, dict) and str(obj.get("type", "")).lower() in VALID_TYPES:
                    candidates.append(json.dumps(obj, ensure_ascii=False))
                    break
            except Exception:
                continue

    for raw in candidates:
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict) and str(obj.get("type", "")).lower() in VALID_TYPES:
                return obj
        except Exception:
            continue
    return None


def _condense_initial_user_msg(user_msg: str, biz_meta: dict[str, Any]) -> str:
    """On Turn 2+, shrink verbose README/sample values while ALWAYS keeping full exact column names & question."""
    marker = "---\n## CÂU HỎI"
    if marker not in user_msg:
        return user_msg
    _, q_part = user_msg.split(marker, 1)
    cols_dir = biz_meta.get("columns_directory") or f"TABLES keys: {biz_meta.get('table_keys')}"
    return (
        f"## CỬA HÀNG `{biz_meta.get('business_id')}`\n"
        f"### DANH MỤC BẢNG & CỘT CHÍNH XÁC:\n{cols_dir}\n"
        f"*(Toàn văn README nằm trong biến `README_TEXT`)*\n"
        f"{marker}{q_part}"
    )


def _compact_history_if_needed(
    messages: list[dict[str, Any]],
    biz_meta: dict[str, Any],
    max_total_chars: int = 12800,
) -> list[dict[str, Any]]:
    """Keep prompt tokens safely below ~6,800 (<< Groq 8,000 TPM limit) without slicing Rulebook or Column Names."""
    total = sum(len(str(m.get("content") or "")) for m in messages)
    if total <= max_total_chars or len(messages) <= 2:
        return messages

    compacted = [
        messages[0],
        {"role": "user", "content": _condense_initial_user_msg(str(messages[1].get("content") or ""), biz_meta)},
    ]
    rest = messages[2:]
    if len(rest) > 2:
        older, latest = rest[:-2], rest[-2:]
        for m in older:
            c = str(m.get("content") or "")
            if len(c) > 450:
                c = c[:280] + "\n...[condensed]...\n" + c[-140:]
            compacted.append({"role": m["role"], "content": c})
    else:
        latest = rest

    for m in latest:
        c = str(m.get("content") or "")
        if len(c) > 2200:
            c = c[:1400] + "\n...[truncated]...\n" + c[-650:]
        compacted.append({"role": m["role"], "content": c})

    return compacted


def _compact_date_ctx(date_ctx: dict[str, Any], question_text: str) -> dict[str, Any]:
    q_low = question_text.lower()
    if any(k in q_low for k in ("tết", "tet", "âm", "tháng chạp", "tháng giêng", "mùng")):
        return date_ctx
    return {k: v for k, v in date_ctx.items() if k != "tet_windows"}


async def solve_question(
    question_item: dict[str, Any],
    *,
    biz_meta: dict[str, Any],
    rulebook: ParsedRulebook,
    calendar: CalendarResolver,
    calendar_csv_path: str,
    llm_client: Any,
    config: DataMateConfig,
    trace_path: Path | None = None,
    question_budget: QuestionBudget | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Solve one DataMate question via ReAct Python execution + self-verification."""
    t0 = time.perf_counter()
    budget = question_budget or (
        llm_client.budget if isinstance(llm_client, BudgetedClient) else QuestionBudget(
            config.max_question_steps, config.max_model_calls, config.question_timeout_sec,
        )
    )
    if not isinstance(llm_client, BudgetedClient) or llm_client.budget is not budget:
        llm_client = BudgetedClient(llm_client, budget)
    qid = question_item["id"]
    biz_id = question_item["business_id"]
    question_text = question_item["question"]
    as_of_date = question_item["as_of_date"]

    date_ctx = calendar.resolve_as_of(as_of_date)
    prompt_date_ctx = _compact_date_ctx(date_ctx, question_text)

    cols_dir = biz_meta.get("columns_directory", "")
    prompt_readme = biz_meta["prompt_readme"]
    prompt_readme = _compact_readme_at_line(prompt_readme, 2900 if config.llm_backend == "chatgpt_web" else 1250)

    schema_digest = biz_meta["schema_digest"]
    if len(schema_digest) > 1650:
        schema_digest = schema_digest[:1580] + "\n... [chi tiết mẫu các cột còn lại xem qua Python]"

    rb_rendered = rulebook.render_for_context(
        f"{biz_meta['prompt_readme'][:1800]}\n{cols_dir}\n{biz_meta['schema_digest'][:1500]}",
        question_text,
        max_chars=7400,
    )

    system_content = f"{_SYSTEM_INSTRUCTIONS}\n---\n## RULEBOOK\n{rb_rendered}"

    # Dynamically fit README & sample preview while NEVER truncating `cols_dir` (exact column names!)
    fixed_overhead = len(system_content) + len(cols_dir) + len(question_text) + 600
    prompt_budget = 28000 if config.llm_backend == "chatgpt_web" else 12800
    avail_for_extra = max(800, prompt_budget - fixed_overhead)
    if len(prompt_readme) + len(schema_digest) > avail_for_extra:
        readme_cap = min(len(prompt_readme), max(450, int(avail_for_extra * 0.48)))
        schema_cap = max(350, avail_for_extra - readme_cap)
        if len(prompt_readme) > readme_cap:
            prompt_readme = _compact_readme_at_line(prompt_readme, max(100, readme_cap - 55))
        if len(schema_digest) > schema_cap:
            schema_digest = schema_digest[: max(100, schema_cap - 55)] + "\n... [mẫu dữ liệu xem trong `TABLES`]"

    user_initial = (
        f"## CỬA HÀNG `{biz_id}`\n"
        f"{prompt_readme}\n\n"
        f"### DANH MỤC BẢNG & TÊN CỘT CHÍNH XÁC (100%):\n{cols_dir}\n\n"
        f"### MẪU GIÁ TRỊ & KHOẢNG NGÀY:\n{schema_digest}\n\n"
        f"---\n"
        f"## CÂU HỎI (`{qid}`)\n"
        f"- **Hỏi:** {question_text}\n"
        f"- **`as_of_date`:** `{as_of_date}` | **`DATE_CONTEXT`:** `{json.dumps(prompt_date_ctx, ensure_ascii=False)}`\n"
        f"Viết 1 khối ```python ... ``` dùng đúng tên cột ở trên và `print()` kết quả ngay."
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": user_initial},
    ]

    trace_steps: list[dict[str, Any]] = []
    raw_final: dict[str, Any] | None = None
    has_valid_execution = False
    last_turn_had_error = False

    def save_progress() -> None:
        if trace_path is not None:
            progress = {
                "id": qid,
                "business_id": biz_id,
                "as_of_date": as_of_date,
                "question": question_text,
                "initial_prompt": {"system": system_content, "user": user_initial},
                "status": "in_progress",
                "turns_used": len(trace_steps),
                "execution_trace": trace_steps,
            }
            trace_path.write_text(json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8")

    def record_step(step: dict[str, Any]) -> None:
        trace_steps.append(step)
        save_progress()

    if (budget.remaining_steps and budget.model_calls < budget.max_model_calls
            and budget.remaining_time > 0 and hasattr(llm_client, "start_conversation")):
        await llm_client.start_conversation()

    with tempfile.TemporaryDirectory(prefix="dm_qstate_") as q_state_dir:
        state_pkl_path = str(Path(q_state_dir) / "session.pkl")

        for turn in range(1, config.max_turns + 1):
            try:
                budget.consume_step()
            except QuestionBudgetExceeded:
                break
            messages = _compact_history_if_needed(messages, biz_meta, max_total_chars=12800)
            max_comp = 2200 if turn < config.max_turns else 1500

            try:
                llm_resp = await llm_client.chat_completion(
                    messages,
                    temperature=config.temperature,
                    max_completion_tokens=max_comp,
                    reasoning_effort="low",
                    seed=config.seed,
                )
            except QuestionBudgetExceeded as exc:
                record_step({"turn": turn, "error": str(exc)})
                break
            except ValueError:
                if config.llm_backend == "chatgpt_web":
                    record_step({"turn": turn, "error": "Invalid ChatGPT Web response"})
                    raise
                messages[1] = {"role": "user", "content": _condense_initial_user_msg(str(messages[1]["content"]), biz_meta)}
                messages = _compact_history_if_needed(messages, biz_meta, max_total_chars=9800)
                try:
                    llm_resp = await llm_client.chat_completion(
                        messages,
                        temperature=config.temperature,
                        max_completion_tokens=1500,
                        reasoning_effort="low",
                        seed=config.seed,
                    )
                except QuestionBudgetExceeded as exc2:
                    record_step({"turn": turn, "error": str(exc2)})
                    break
                except Exception as exc2:
                    record_step({"turn": turn, "error": str(exc2)})
                    if config.llm_backend == "chatgpt_web":
                        raise
                    break
            except Exception as exc:
                record_step({"turn": turn, "error": str(exc)})
                if config.llm_backend == "chatgpt_web":
                    raise
                break

            content = llm_resp["content"]
            code = extract_python_code(content)
            json_ans = extract_final_json(content)
            logger.info("%s turn %d: received response (%d chars, code=%s, json=%s)", qid, turn, len(content), bool(code), bool(json_ans))

            if code:
                try:
                    sandbox_timeout = min(config.sandbox_timeout_sec, max(1, int(budget.require_time())))
                except QuestionBudgetExceeded as exc:
                    record_step({"turn": turn, "error": str(exc)})
                    break
                sbx = await execute_python_in_sandbox(
                    code,
                    bundle_pkl=biz_meta["bundle_pkl"],
                    as_of_date=as_of_date,
                    calendar_csv=calendar_csv_path,
                    date_ctx=date_ctx,
                    timeout_sec=sandbox_timeout,
                    state_pkl=state_pkl_path,
                )
                logger.info("%s turn %d: sandbox ok=%s, stdout=%d chars, stderr=%d chars", qid, turn, sbx["ok"], len(sbx["stdout"]), len(sbx["stderr"]))
                if sbx["ok"]:
                    has_valid_execution = True
                    last_turn_had_error = False
                else:
                    last_turn_had_error = True

                record_step({
                    "turn": turn,
                    "key_index": llm_resp.get("key_index"),
                    "usage": llm_resp.get("usage"),
                    "assistant_content": content,
                    "code": code,
                    "sandbox_ok": sbx["ok"],
                    "stdout": sbx["stdout"],
                    "stderr": sbx["stderr"],
                    "submitted": sbx["submitted"],
                })

                # Accept submit_answer(...) only after its Python calculation executed successfully.
                if sbx["ok"] and isinstance(sbx["submitted"], dict):
                    raw_final = sbx["submitted"]
                    break

                # Strip premature guessed JSON after the python block from history
                first_code_end = content.rfind("```")
                clean_assistant = content[: first_code_end + 3] if first_code_end != -1 else content
                messages.append({"role": "assistant", "content": clean_assistant})

                obs_parts: list[str] = []
                if sbx["stdout"]:
                    obs_parts.append(f"STDOUT:\n{_truncate_for_turn(sbx['stdout'], 1800)}")
                if sbx["stderr"]:
                    obs_parts.append(f"STDERR:\n{_truncate_for_turn(sbx['stderr'], 1000)}")
                if not obs_parts:
                    obs_parts.append("(Code chạy không lỗi nhưng không có kết quả in ra. Hãy `print()` kết quả!)")

                if not sbx["ok"]:
                    if turn == config.max_turns - 1:
                        obs_parts.append(
                            "Lượt cuối: viết khối ```python ... ``` sửa lỗi trên và gọi `submit_answer(type, answer)` ngay trong Python (KHÔNG tự đoán số!)."
                        )
                    else:
                        obs_parts.append("Hãy sửa lỗi Python trên dựa vào `DANH MỤC BẢNG & TÊN CỘT CHÍNH XÁC` và chạy lại.")
                elif turn == config.max_turns - 1:
                    obs_parts.append(
                        "Đối chiếu STDOUT với Rulebook (§1–§10, làm tròn, ĐVT cơ bản, `table` vs `list`, `unanswerable` §7). Nếu STDOUT đã có kết quả đúng -> xuất ```json {\"type\": ..., \"answer\": ...} ```; nếu cần tính nốt bước cuối -> viết ```python ... ``` kèm `submit_answer(...)`."
                    )
                else:
                    obs_parts.append(
                        "Đối chiếu STDOUT với Rulebook (§1–§10, làm tròn, ĐVT cơ bản, `table` vs `list`, `unanswerable` §7). Nếu đã chính xác 100%, xuất khối ```json {\"type\": ..., \"answer\": ...} ```; nếu cần sửa/kiểm chứng thêm, viết khối ```python ... ```."
                    )
                feedback = "\n".join(obs_parts)
                messages.append({"role": "user", "content": feedback})
                trace_steps[-1]["user_feedback"] = feedback
                save_progress()
                continue

            record_step({
                "turn": turn,
                "key_index": llm_resp.get("key_index"),
                "usage": llm_resp.get("usage"),
                "assistant_content": content,
                "parsed_json": json_ans,
            })

            # Hard Verification Gate: NEVER accept guessed JSON if zero scripts succeeded OR right after a script crash!
            if json_ans is not None and has_valid_execution and not last_turn_had_error:
                raw_final = json_ans
                break

            messages.append({"role": "assistant", "content": content or "(empty)"})
            if not has_valid_execution or last_turn_had_error:
                messages.append({
                    "role": "user",
                    "content": "KHÔNG đoán đáp án khi code vừa lỗi hoặc chưa chạy! Viết khối ```python ... ``` tính toán thực tế (có thể gọi `submit_answer(...)` ở cuối script).",
                })
            else:
                messages.append({
                    "role": "user",
                    "content": "Xuất đáp án cuối cùng dưới dạng khối ```json {\"type\": \"...\", \"answer\": ...} ``` hợp lệ theo Luật §9.",
                })
            trace_steps[-1]["user_feedback"] = messages[-1]["content"]
            save_progress()

    if not has_valid_execution:
        raw_final = {"type": "abstain"}

    final_record = sanitize_submission_record(qid, raw_final, question_text)
    elapsed = round(time.perf_counter() - t0, 3)
    ans_obj = {k: v for k, v in final_record.items() if k != "id"}
    code_blocks = [
        f"[Step {s.get('turn', idx + 1)}]\n{s['code']}"
        for idx, s in enumerate(trace_steps)
        if s.get("code")
    ]
    out_blocks = [
        f"[Step {s.get('turn', idx + 1)}]\n{(s.get('stdout') or '') + (s.get('stderr') or '')}".strip()
        for idx, s in enumerate(trace_steps)
        if s.get("stdout") or s.get("stderr")
    ]
    think_blocks = [
        f"[Turn {s.get('turn', idx + 1)}] {s['thinking']}"
        for idx, s in enumerate(trace_steps)
        if s.get("thinking")
    ]
    log_payload = {
        "id": qid,
        "answer": ans_obj,
        "elapsed_ms": int(round(elapsed * 1000)),
        "thinking": "\n".join(think_blocks) if think_blocks else None,
        "code": "\n\n".join(code_blocks) if code_blocks else "src.agents.agent::solve_question",
        "output": "\n\n".join(out_blocks) if out_blocks else "",
        "business_id": biz_id,
        "as_of_date": as_of_date,
        "question": question_text,
        "initial_prompt": {"system": system_content, "user": user_initial},
        "final_answer": final_record,
        "status": "complete",
        "elapsed_time": elapsed,
        "turns_used": len(trace_steps),
        "execution_trace": trace_steps,
        "question_budget": budget.summary(),
    }
    return final_record, log_payload


def _truncate_for_turn(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    h = int(limit * 0.65)
    t = limit - h
    return f"{text[:h]}\n...[truncated]...\n{text[-t:]}"
