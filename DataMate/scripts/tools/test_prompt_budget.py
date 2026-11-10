import sys, json, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.data.profiler import compile_business_bundle
from src.domain.rulebook import CalendarResolver, ParsedRulebook
from src.domain.query_normalizer import normalize_vietnamese_query
from src.domain.few_shot_router import FewShotRouter

data_dir = Path('datasets/public_test')
cache_root = Path('.cache')
rulebook = ParsedRulebook.from_file(data_dir / 'rulebook.md')
calendar = CalendarResolver(data_dir / 'calendar.csv')
few_shot_router = FewShotRouter()

with open(data_dir / 'questions.jsonl', 'r', encoding='utf-8') as f:
    questions = [json.loads(line) for line in f]

condensed_guide = """\
Bạn lập kế hoạch truy vấn dữ liệu DataMate. Trả đúng một đối tượng JSON:
- {"mode":"tool","tool":"aggregate|compare|ratio|values|lookup|resolve_entity|resolve_period|convert_units|balance|rank|debt_flow|revenue_clean","args":{...}}
- {"mode":"final","type":"number|percent|string|date|boolean|list|table|unanswerable|abstain","answer":...}
- {"mode":"python","reason":"tool hiện có không biểu diễn được phép tính"}

Cấu trúc args các tool chính:
- `aggregate`: {"tables":["..."],"prep":{"ffill_group_by":"mã_đơn","ffill":["ngày","trạng_thái"],"dedupe_exact":true},"join":{"table":"...","left_on":"...","right_on":"...","columns":["..."]},"filters":[{"column":"...","op":"eq|neq|in|contains|not_contains|gt|gte|lt|lte|is_null|not_null","value":...}],"period":{"column":"...","from":"YYYY-MM-DD","to":"YYYY-MM-DD"|kind:"today|yesterday|this_week|last_week|this_month|previous_month|ytd","as_of_date":"..."},"shift":{"column":"...","kind":"morning|afternoon"},"metric":{"op":"sum|count_rows|count_distinct|avg|min|max|sum_product|sum_difference","column":"...","number_kind":"money|qty|plain"},"group_by":["..."],"sort":"desc","limit":10}
- `compare` & `ratio`: args như aggregate + "variants":[{"period":{...}},{"period":{...}}]. mode: "difference"|"percent_change".
- `values`: {"tables":["..."],"column":"..."} | `lookup`: {"tables":["..."],"columns":["..."]}
- `revenue_clean`: {"tables":["..."],"order_id_col":"...","date_col":"...","amount_col":"...","status_col":"...","return_table":"...","filters":[...],"period":{...},"shift":{...},"threshold":...,"variants":[...],"mode":"revenue|order_count|avg_order_value|cancel_rate|compare_percent|compare_diff|peak_day|lowest_day|count_days_gte|list"} (Tự khử trùng, ffill, loại huỷ/trả).
- `rank`: {"tables":["..."],"prep":{...},"join":{...},"filters":[...],"period":{...},"shift":{...},"entity_col":"...","code_col":"...","entity_type":"customer|item|staff|general","metric":{"op":"sum|count_distinct|count_rows","column":"..."},"k":5,"sort":"desc","output_format":"list|table","table_columns":["..."]} (Tự gom biến thể tên, bỏ Khách lẻ/vãng lai khi entity_type=customer; bỏ Phí phục vụ khi entity_type=item).
- `debt_flow`: {"order_table":"...","payment_table":"...","order_id_col":"...","payment_order_id_col":"...","order_date_col":"...","payment_date_col":"...","order_total_col":"...","payment_amount_col":"...","payment_method_col":"...","status_col":"...","customer_col":"...","customer_name_col":"...","customer_filter":"...","period":{...},"cutoff_date":"...","k":3,"output_format":"table|list","table_columns":["khach_hang","so_tien_no"],"mode":"both|debt_added|repayment|total_outstanding|debtor_count|outstanding_top_k"}

Quy tắc bắt buộc:
1. BÁN CHẠY NHẤT / BÁN NHIỀU NHẤT (Rulebook §3): Xếp theo SỐ LƯỢNG (cột 'Quy ra ĐV lẻ', 'so_luong', 'Số lượng sản phẩm'), TUYỆT ĐỐI KHÔNG xếp theo Doanh thu / Thành tiền trừ khi hỏi rõ 'doanh thu cao nhất'.
2. BẢNG CÔNG NỢ / TOP KHÁCH NỢ: Cột 1 LUÔN LẤY TÊN KHÁCH HÀNG (từ cột Tên/Đối tác/Bên mua), chỉ dùng mã khách nếu hoàn toàn không có cột tên.
3. ĐƠN GIÁ BÌNH QUÂN / GIÁ NHẬP BÌNH QUÂN: Lấy tổng tiền chia tổng số lượng, không lấy sum(Thành tiền).
4. Chỉ dùng tên bảng/cột có trong danh mục. Không bịa đặt.
5. Sau kết quả tool: nếu đủ dữ liệu trả mode=final; nếu thiếu bằng chứng gọi tool khác hoặc mode=python.
"""

print(f"condensed_guide length: {len(condensed_guide)}")

max_len = 0
for i, q in enumerate(questions[:50]):
    biz = compile_business_bundle(data_dir, q['business_id'], cache_root)
    sys_len = len(condensed_guide) + 1250 + 3000
    user_len = 1600 + min(len(biz.get('columns_directory','')), 2500) + 600 + 500 + len(q['question']) + 200
    tot = sys_len + user_len
    if tot > max_len: max_len = tot

print(f"Max total chars with new budgeting across first 50 questions: {max_len}")
print(f"Estimated max tokens: ~{max_len / 2.7:.0f} tokens (Context limit: 8192)")

