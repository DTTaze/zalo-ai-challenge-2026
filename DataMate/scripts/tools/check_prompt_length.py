import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.data.profiler import compile_business_bundle
from src.domain.rulebook import CalendarResolver, ParsedRulebook
from src.domain.query_normalizer import normalize_vietnamese_query
from src.domain.few_shot_router import FewShotRouter
from src.agents.tool_agent import _TOOL_GUIDE, _smart_readme

data_dir = Path('datasets/public_test')
cache_root = Path('.cache')
rulebook = ParsedRulebook.from_file(data_dir / 'rulebook.md')
calendar = CalendarResolver(data_dir / 'calendar.csv')
few_shot_router = FewShotRouter()

with open(data_dir / 'questions.jsonl', 'r', encoding='utf-8') as f:
    questions = [json.loads(line) for line in f]

print(f"Total questions: {len(questions)}")
max_system_len = 0
max_user_len = 0
max_total_len = 0

for i, q_item in enumerate(questions[:50]):
    biz_meta = compile_business_bundle(data_dir, q_item['business_id'], cache_root)
    question = q_item['question']
    normalized_q = normalize_vietnamese_query(question)
    context = calendar.resolve_as_of(q_item['as_of_date'])
    relevant_rules = rulebook.render_for_context(
        biz_meta.get('prompt_readme', '') + '\n' + biz_meta.get('columns_directory', ''),
        f"{question}\n{normalized_q}",
        max_chars=3200,
    )
    exemplars_md = few_shot_router.render_prompt_section(f"{question} {normalized_q}", top_k=2)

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
        f"CỬA HÀNG: {q_item['business_id']}\n"
        f"README: {readme_full}\n"
        f"DANH MỤC BẢNG & CỘT CHÍNH XÁC:\n{cols_dir}\n"
        f"MẪU GIÁ TRỊ:\n{schema_digest}\n"
        f"{q_section}\nAS_OF_DATE: {q_item['as_of_date']}\n"
        f"DATE_CONTEXT: {date_ctx_str}\n"
        "Hãy trả JSON kế hoạch tool đầu tiên; nếu phép tính phức tạp hơn tool cho phép, chọn mode=python."
    )

    # Hard cap prompt size at 13,500 chars
    total_prompt_chars = len(system) + len(user)
    if total_prompt_chars > 13500:
        excess = total_prompt_chars - 13500
        if len(relevant_rules) > 1500:
            cut = min(len(relevant_rules) - 1500, excess)
            relevant_rules = relevant_rules[:-cut].rsplit("\n", 1)[0]
            system_parts[-1] = "## RULEBOOK LIÊN QUAN\n" + relevant_rules
            system = "\n\n".join(system_parts)
            total_prompt_chars = len(system) + len(user)
            excess = max(0, total_prompt_chars - 13500)
        if excess > 0:
            readme_full = _smart_readme(readme_full, max_chars=max(500, len(readme_full) - excess))
            user = (
                f"CỬA HÀNG: {q_item['business_id']}\n"
                f"README: {readme_full}\n"
                f"DANH MỤC BẢNG & CỘT CHÍNH XÁC:\n{cols_dir}\n"
                f"MẪU GIÁ TRỊ:\n{schema_digest}\n"
                f"{q_section}\nAS_OF_DATE: {q_item['as_of_date']}\n"
                f"DATE_CONTEXT: {date_ctx_str}\n"
                "Hãy trả JSON kế hoạch tool đầu tiên; nếu phép tính phức tạp hơn tool cho phép, chọn mode=python."
            )

    tot = len(system) + len(user)
    if tot > max_total_len:
        max_total_len = tot
        max_system_len = len(system)
        max_user_len = len(user)
        print(f"[{i}] {q_item['id']} ({q_item['business_id']}): Total Chars={tot} (System={len(system)}, User={len(user)})")
        print(f"     Details: _TOOL_GUIDE={len(_TOOL_GUIDE)}, exemplars={len(exemplars_md)}, rules={len(relevant_rules)}, readme={len(readme_full)}, cols={len(biz_meta.get('columns_directory', ''))}, schema_digest={len(biz_meta.get('schema_digest', '')[:1600])}, date_ctx={len(json.dumps(context, ensure_ascii=False)[:1500])}")

print(f"Max total chars across first 50: {max_total_len}")
