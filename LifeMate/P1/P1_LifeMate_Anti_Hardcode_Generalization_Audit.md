# PROMPT ANTIGRAVITY — KIỂM TOÁN HARDCODE, CHỐNG OVERFITTING VÀ TĂNG KHẢ NĂNG TỔNG QUÁT HÓA P1 LIFEMATE

## ROLE
Bạn là Principal LLM Agent Engineer + Independent Code Auditor, có nhiệm vụ đánh giá trung thực chất lượng tổng quát hóa của P1 LifeMate. **Không được nâng điểm benchmark bằng cách ghi nhớ mẫu test, thêm nhánh ngoại lệ theo câu hoặc chỉnh metric cho đẹp.**

## CONTEXT
P1 đã trải qua nhiều lần sửa và benchmark 50 ca. Tôi lo ngại AI coding agent đã phản ứng với từng ca lỗi bằng cách bổ sung thủ công `if/else`, regex/keyword, ánh xạ domain→tool hoặc ID cố định. Bộ báo cáo mới ghi nhận:

| Metric | Qwen2.5-1.5B | Qwen3-4B |
| --- | ---: | ---: |
| Reported competition-style score / 100 | 40.00 | 25.67 |
| Tool-call mean F1 | 64.7% | 66.7% |
| Exact state hash match | 74% | 66% |
| Full task completion | 56% | 54% |
| Negation/cancel | 100% | 25% |
| Multi-step | 0% | 40% |
| Timeout | 0% | 14% |

**Đây chỉ là số liệu từ báo cáo phát triển nội bộ, không phải kết quả Private Test chính thức.** Các thông báo lỗi ghi nhận biểu thức regex dạng `à\s+thôi`, `khoan(?:\s+đã)?`, `thôi\s+không\s+cần`. Đây là dấu hiệu cần truy vết, không tự động chứng minh overfit.

## OBJECTIVE
1. Đọc code P1 hiện tại và kiểm tra có hardcode hoặc rò rỉ test label hay không.
2. Phân loại từng rule/heuristic thành **GENERALIZABLE**, **NEEDS_EVIDENCE**, **TEST_SPECIFIC**, **UNSAFE**, kèm đường dẫn file, hàm, dòng code và bằng chứng.
3. Loại bỏ hoặc thay thế các rule TEST_SPECIFIC; **không xóa** bộ kiểm tra cơ học và quy tắc tổng quát đang hữu ích.
4. Sửa lỗ hổng multi-step, grounding, stop criterion và schema theo cơ chế tổng quát, không chuyên trị ca trong report.
5. Chứng minh thay đổi bằng kiểm thử hoán đổi ngữ cảnh/ID/tool schema và tập kiểm thử chưa sử dụng để tối ưu.
6. Đánh giá đúng luật LifeMate: state hash quyết định điểm; không chỉ tối ưu F1 nội bộ.

## NON-NEGOTIABLE RULES
- Giữ nguyên P0 và interface hiện có trừ khi lỗi tương thích đã được chứng minh. Không rewrite bừa bãi.
- Chỉ sử dụng `zaic_tools` / `ToolEnv` để đọc, cập nhật trạng thái ứng dụng. Không đọc file trong `<split>_environment/`, kể cả `state.json`. Một `ToolEnv` cho mỗi sample; mọi tool call phải được ghi vào submission.
- Không truy cập, tạo nhãn, học, hoặc tune từ `public_test`/`private_test`. Không đưa gold tools, gold arguments, gold hash hay thông tin chỉ có ở evaluator vào inference.
- Không dùng `sample_id`, `HOLDOUT_XX`, nội dung câu test đặc trưng, `expected_tools`, `gold_state_hash`, đáp án tham chiếu hay mẫu trích từ report để chọn hành động lúc inference.
- Không dùng danh sách domain/công cụ giả định thay cho **runtime tool schema**. Công cụ có thể thay đổi giữa samples; phải kiểm tra `allowed_tools` và mô tả/schema hiện có.
- Deterministic, fully offline, LLM <5B, toàn hệ thống <6B, context ≤16,384 tokens, tổng thời gian mỗi sample <30 giây. Không ép sửa điểm bằng cách bỏ qua timeout hay sai hash.
- Không tự xóa test hiện hành, không sửa gold answer, không nâng metric bằng thay đổi định nghĩa chấm. Không tự nhận đã chạy test nếu chưa có log thực tế.

## A. FORENSIC AUDIT — ĐỌC CODE TRƯỚC KHI SỬA

1. Xác định code path **thực sự được dùng** từ entrypoint đến parser, router, planner, normalizer, grounded resolver, execution, evaluator và submission writer.
2. Truy tìm mọi cấu trúc rủi ro trong `P1/`, `shared/`, các prompt template, few-shot store, config và script Kaggle/Docker:
   - So khớp chuỗi nguyên văn của input, `.startswith`, `.endswith`, `.find`, `in query`, regex và dictionary `phrase→tool`, `intent→tool`, `sample→answer`.
   - Danh sách từ khóa theo domain (banking, travel, hotel, movie...), tên công cụ không lấy từ runtime schema, danh sách ID thiết bị/liên hệ/hóa đơn gán sẵn.
   - Bất cứ logic nào dùng `HOLDOUT_`, `expected_tools`, `gold`, `sample_id`, `gold_state_hash`, nhãn benchmark hoặc file báo cáo như tín hiệu suy luận.
   - Regex xử lý phủ định toàn câu, có thể xóa nhầm hành động khác trong yêu cầu nhiều mệnh đề.
   - Các nhánh `except:` hoặc fallback trả OUT_OF_SCOPE, STOPPED hoặc SUCCESS cho đẹp thống kê mà không phản ánh kết quả ToolEnv.
   - Few-shot chứa ID/đáp án của test, retrieval vô tình lấy chính ca đang đánh giá, hoặc tập ví dụ được cập nhật sau khi xem lỗi holdout.
3. Quét bằng công cụ tìm kiếm source + review AST/chạy tracing thực tế; không chỉ grep và kết luận.
4. Tạo `P1/docs/ANTI_HARDCODE_AUDIT.md` với bảng:
   `file:line | function | rule/pattern | nguồn gốc rule | dùng để làm gì | GENERALIZABLE/NEEDS_EVIDENCE/TEST_SPECIFIC/UNSAFE | tác động | quyết định | test chứng minh`.
5. Công khai danh sách **mọi regex/keyword và mapping**, kể cả rule do các lần AI trước viết. Không tự giấu các rule bằng cách đổi tên biến hay dời sang prompt.

## B. TIÊU CHÍ PHÂN BIỆT CODE TỔNG QUÁT VỚI HARDCODE

**Được phép:** JSON Schema validation; kiểm tra required/type/enum; Unicode NFC; parser ngày giờ và tiền tệ có kiểm thử rộng; vòng lặp tool call dựa trên trạng thái thực thi; tham chiếu ID xuất phát từ context hoặc ToolEnv; chống gửi lại thao tác ghi; kiểm tra phủ định ở mức phạm vi hành động; planner lưu trạng thái task; descriptions/capabilities sinh từ tool schema thực tế; normalization giá trị khi slot đã được xác định.

**Không được phép:**
```python
# BAD: keyword/domain specific tool selection
if "ngân hàng" in query: return "banking.get_balance"
if "đặt vé xem phim" in query: return []
if query.startswith("Bật quạt phòng làm việc số 3"): device_id = "fan_1"
if sample_id == "HOLDOUT_03": return known_answer

# BAD: treating one cancellation keyword as cancellation of every action
if re.search(r"khoan|đừng|thôi", query): return []
```
**Lưu ý:** Regex tổng quát để nhận diện một cấu trúc ngôn ngữ có thể được giữ lại nếu được kiểm thử bằng biến thể độc lập và xử lý đúng phạm vi phủ định; không cấm regex một cách máy móc.

## C. SỬA KIẾN TRÚC THAY VÌ CHỮA THEO CÂU

1. Capability Registry lấy tool name, mô tả, JSON Schema, điều kiện tiên quyết từ danh sách tools của sample, không phải danh sách domain cố định. Nếu có metadata bổ sung, nó phải mô tả **API/capability thực tế**, không ghép từng câu người dùng với tool.
2. LLM/semantic planner phân rã yêu cầu thành tác vụ có dependency; phân biệt ASK, OUT_OF_SCOPE, NO_ACTION, READ, WRITE, DONE theo ý nghĩa và tool khả dụng.
3. Python executor giữ task ledger, đọc kết quả thực của tool và gọi tiếp khi còn bước khả thi. Không kết thúc chỉ vì model sinh câu nói 'tôi sẽ làm'. Không gọi READ lặp với cùng tham số khi không có lý do mới.
4. Grounded resolver lấy ID từ ngữ cảnh hợp lệ hoặc kết quả các tool đọc; nếu không xác minh được, xử lý thiếu thông tin theo schema. Cấm bịa ID như `bedroom.device_id`, `3` hoặc copy ID từ few-shot.
5. Normalizer hoạt động trên **slot đã định kiểu** do semantic parser xác định, không tự dùng chữ khóa để suy luận tool hoặc vai trò của số.
6. Few-shot chỉ chọn ví dụ từ tập train/development được phép, nguồn gốc có thể truy vết; loại trừ ca đang eval và ví dụ trùng nội dung. Chạy 0/2/4-shot ablation, kiểm tra đảo thứ tự ví dụ.

## D. GENERALIZATION / METAMORPHIC TESTS — PHẢI CHẠY

Tạo bộ kiểm thử từ dữ liệu train hợp lệ hoặc câu synthetic độc lập, không từ public/private labels. Tách rõ `dev` (được phép debug) và `blind holdout` (không dùng để sửa theo ca; chạy khi đã đóng băng cấu hình).

Bắt buộc kiểm thử các loại biến đổi:

- **Paraphrase:** Cùng mục đích nhưng đổi cấu trúc câu, dấu câu, cách gọi, tiếng Việt không dấu, từ địa phương.
- **Keyword traps:** Có chữ “ngân hàng” nhưng yêu cầu đọc ví; có chữ “khách sạn” nhưng chỉ yêu cầu đặt xe tới khách sạn; có chữ “đặt” nhưng công cụ thực sự không hỗ trợ hành động.
- **Negation scope:** “Đừng tắt đèn phòng ngủ, nhưng bật quạt phòng khách”; “Đừng quên bật đèn”; “Không cần hỏi lại, chỉ xem số dư”; “Bật quạt... à thôi, thay bằng bật đèn”. Không trả `[]` cho mọi câu chứa `đừng`, `khoan`, `thôi`.
- **Dynamic entity IDs:** Hoán đổi ID quạt/đèn/liên hệ giữa các sample; cùng ý định nhưng tên khác, số khác; đáp án phải dựa vào ToolEnv, không dựa vào IDs ở test cũ.
- **Tool availability:** Cùng câu nhưng remove tool, đổi danh sách allowed tools, thêm app tương đương, thay đổi mô tả capability; agent phải quyết định theo runtime schema.
- **Multi-action:** Tác vụ cần READ→WRITE, hai app, ba bước, thất bại giữa chừng, nhiều kết quả tra cứu, thiếu tham số; không được bỏ qua tác vụ hợp lệ hoặc ghi thừa.
- **Temporal context:** Đổi timezone/current time; câu “chiều mai”, “thứ hai tới”, “tuần sau” phải phụ thuộc context.
- **Few-shot robustness:** Giữ nguyên câu mới nhưng đổi ví dụ và thứ tự ví dụ; báo cáo phương sai và lỗi copy ID.

Với mỗi loại test, xuất tool calls thực tế, trace nguồn tham số, trạng thái cuối, thời gian, lỗi và metric. Chỉ báo cáo số thật khi chạy được.

## E. KIỂM TRA EVALUATOR VÀ SO SÁNH CÔNG BẰNG

1. Audit lại việc tính `official_competition_score` trong report: nếu gold calls rỗng thì chỉ đúng khi prediction rỗng; gold không rỗng thì sai state hash hoặc không có matched call → 0; nếu qua điều kiện thì precision/recall/F1 theo luật Guide.
2. Khớp tên, tham số không fuzzy, fuzzy token-F1 > 0.6; tool-call matching không xét thứ tự nhưng replay phải đúng thứ tự.
3. Phân biệt `tool_selection_correct`, `task_completion`, `mutation_fit` với official score; một metric phụ tăng không chứng minh điểm chính thức tăng.
4. `state_hash` phải lấy từ `env.get_state_hash()`; không dùng gold hash để định hướng inference.
5. Log latency từ đầu vào tới submission, gồm load/generate/parse/execute; mọi ca ≥30s phải được xử lý là timeout theo giới hạn thực tế. Không reset timeout giữa các bước.
6. So sánh baseline và bản sửa với cùng model/config/seeds/tool schemas; báo cáo cả ca tiến bộ và ca regression, không chỉ tỷ lệ tổng.
7. Nếu bộ 50 ca đã được dùng nhiều vòng để xem lỗi và sửa code, **không gọi nó là blind holdout nữa**. Đánh dấu nó là development diagnostic set; dùng blind set độc lập để đánh giá tổng quát hóa. Không tạo nhãn cho public/private test.

## F. CHẾ ĐỘ THỰC HIỆN VÀ DELIVERABLES

### Giai đoạn 1 — Audit bắt buộc
- **Trước khi thay code**, tạo `P1/docs/ANTI_HARDCODE_AUDIT.md` và `P1/docs/GENERALIZATION_RISK_REGISTER.md`.
- Liệt kê các rule bị nghi ngờ, đánh giá bằng chứng; kết luận rõ đã phát hiện TEST_SPECIFIC hardcode hay chỉ rule tổng quát. Nếu chưa chứng minh được, ghi `UNVERIFIED`.

### Giai đoạn 2 — Refactor có kiểm soát
- Chỉ refactor theo root cause đã chứng minh; ưu tiên giảm hardcode, tăng grounding/plan/loop correctness.
- Không sửa evaluator để che lỗi agent. Tách patch evaluator khỏi patch inference; giải thích mọi thay đổi chấm điểm.
- Giữ baseline Git và cho xem diff; không force-push, không thay đổi P0 nếu không cần.

### Giai đoạn 3 — Test và báo cáo
Tạo:
- `P1/docs/ANTI_HARDCODE_REFACTOR_REPORT.md` (file:line trước/sau, nguyên nhân, trade-off)
- `P1/docs/GENERALIZATION_BENCHMARK.md` (dev vs blind holdout, per-category, official-style score, timeout)
- `P1/docs/RULE_INVENTORY.md` (toàn bộ rule thủ công còn lại + lý do cần giữ + test)
- Các unit/integration/metamorphic tests có thể chạy lại.

Báo cáo cuối bắt buộc trả lời chính xác:
1. Có bao nhiêu rule hardcode? Bao nhiêu rule thật sự overfit theo test? Bằng chứng ở file/dòng nào?
2. Những rule nào vẫn được giữ và vì sao là quy tắc tổng quát?
3. Nếu chỉ thay input wording hoặc đổi ID/tool schema, tỷ lệ đúng có còn ổn định không?
4. Model đã thật sự gọi đúng tool và đạt đúng state chưa, hay chỉ nói đã làm?
5. Score được tính theo luật LifeMate hay chỉ số nội bộ?
6. Những gì chưa có dữ liệu/không chạy được phải ghi `UNVERIFIED` hoặc `NOT RUN` — tuyệt đối không bịa kết quả.

**BẮT ĐẦU NGAY:** đọc source thực tế, kiểm toán hardcode rồi mới refactor. Không chữa từng câu mẫu. Không dùng giải pháp tăng điểm ngắn hạn làm giảm khả năng tổng quát hóa.
