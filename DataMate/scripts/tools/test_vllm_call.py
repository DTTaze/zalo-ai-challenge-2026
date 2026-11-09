import asyncio, httpx, time, json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.data.profiler import compile_business_bundle
from src.domain.rulebook import CalendarResolver, ParsedRulebook
from src.domain.query_normalizer import normalize_vietnamese_query
from src.domain.few_shot_router import FewShotRouter
from src.agents.tool_agent import _TOOL_GUIDE, _smart_readme, _DECISION_JSON_SCHEMA

data_dir = Path('datasets/public_test')
cache_root = Path('.cache')
rulebook = ParsedRulebook.from_file(data_dir / 'rulebook.md')
calendar = CalendarResolver(data_dir / 'calendar.csv')
few_shot_router = FewShotRouter()

with open(data_dir / 'questions.jsonl', 'r', encoding='utf-8') as f:
    q_item = json.loads(f.readline())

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

q_section = f"CÂU HỎI GỐC: {question}\nCÂU HỎI ĐÃ CHUẨN HÓA: {normalized_q}"
user = (
    f"CỬA HÀNG: {q_item['business_id']}\n"
    f"README: {readme_full}\n"
    f"DANH MỤC BẢNG & CỘT CHÍNH XÁC:\n{cols_dir}\n"
    f"MẪU GIÁ TRỊ:\n{schema_digest}\n"
    f"{q_section}\nAS_OF_DATE: {q_item['as_of_date']}\n"
    f"DATE_CONTEXT: {date_ctx_str}\n"
    "Hãy trả JSON kế hoạch tool đầu tiên; nếu phép tính phức tạp hơn tool cho phép, chọn mode=python."
)

messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
print("Prompt characters:", len(system) + len(user))

async def test():
    async with httpx.AsyncClient(timeout=180.0) as client:
        payload = {
            "model": "Qwen/Qwen2.5-14B-Instruct-AWQ",
            "messages": messages,
            "max_tokens": 512,
            "temperature": 0.0,
            "extra_body": {"guided_json": _DECISION_JSON_SCHEMA}
        }
        t0 = time.perf_counter()
        print("Posting to vLLM with guided_json...")
        resp = await client.post("https://zalo-aic.ptquanh.com/v1/chat/completions", json=payload)
        t1 = time.perf_counter()
        print(f"Done in {t1-t0:.2f}s! Status: {resp.status_code}")
        if resp.status_code == 200:
            print("Response:\n", resp.json()["choices"][0]["message"]["content"])
        else:
            print("Error response:\n", resp.text)

asyncio.run(test())

