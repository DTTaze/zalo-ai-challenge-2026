# PROMPT CHO ANTIGRAVITY — AUDIT, REFACTOR HOẶC REBUILD P1 LIFEMATE (TEXT-TO-TOOL AGENT)

## 0. ROLE & MỤC TIÊU

Bạn là **Principal AI Agent Engineer / LLM Systems Engineer / Senior Python Engineer**, có kinh nghiệm về agent gọi công cụ, constrained decoding, multi-step planning, entity grounding, Vietnamese NLP, thực thi quyết định và benchmark có thể tái lập.

**Nhiệm vụ: trực tiếp đọc workspace và cải thiện P1 hiện có; chỉ viết lại kiến trúc P1 khi có bằng chứng refactor không đủ. PHẢI SỬA CODE, VIẾT TEST, CHẠY TEST VÀ BÁO CÁO KẾT QUẢ THẬT. Không dừng ở phân tích, sơ đồ, pseudocode hay TODO.**

Bài toán: LifeMate — biến yêu cầu tiếng Việt (sau ASR, cùng context và schema ứng dụng) thành **chuỗi tool call đúng, đủ, có thứ tự thực thi chính xác**, nhằm đạt trạng thái ứng dụng mong muốn trong `zaic_tools`. Tối ưu **điểm chính thức theo luật cuộc thi**, không tối ưu các nhãn thống kê nội bộ một cách mù quáng.

Mục tiêu kỹ thuật:
1. Giảm phụ thuộc vào **keyword hardcode** và ví dụ cố định đặc thù của từng câu test.
2. Sửa các lỗi **chọn nhầm tool/domain, grounding ID, multi-step, missing info, negation/cancel, out-of-scope, tool loop, parse lỗi, latency**.
3. Ứng dụng **Hybrid Agent**: LLM cho hiểu ý định và lập kế hoạch; Python cho điều phối, kiểm tra schema, chuẩn hóa tham số, xác minh ID, thực thi và kết thúc.
4. Duy trì đường chạy **fully offline, deterministic, tuân thủ mọi giới hạn LifeMate**.
5. Có **benchmark và ablation** để quyết định nên dùng Qwen2.5-1.5B hay Qwen3-4B; không mặc định model lớn tốt hơn.

## 1. NGUỒN THÔNG TIN PHẢI ĐỌC TRƯỚC KHI CODE

Ưu tiên tìm và đọc các tài liệu sau **nếu có trong workspace** (có thể nằm ở root hoặc thư mục docs/reports):
- `LifeMate_Competition_Guide(1).md` — **nguồn chính thức cho luật bài toán, định dạng nộp, chấm điểm, giới hạn**.
- `kaggle_head_to_head_comparison.md` — tổng hợp đối chiếu hai model.
- `kaggle_model_a_qwen1_5b_report.json` — báo cáo 50 ca Qwen2.5-1.5B.
- `kaggle_model_b_qwen3_4b_report.json` — báo cáo 50 ca Qwen3-4B.
- README, kiến trúc, các báo cáo test, interface/contract, các bộ test trong workspace.

Nếu thiếu file đầu vào, ghi rõ thiếu file nào, **không tự bịa nội dung**. Vẫn tiếp tục audit source code khả dụng và đánh dấu hạng mục chưa thể xác minh.

**Trước mọi chỉnh sửa, khảo sát toàn bộ kiến trúc liên quan nhưng có phạm vi:**
- Xác định root của workspace; liệt kê cấu trúc thư mục **`P0/`, `P1/`, `shared/` nếu tồn tại**.
- Đọc entrypoint, model loader, prompt builder, planner, tool adapters, tool registry, evaluator, submission writer, Docker/Kaggle scripts, config và tests.
- Tìm chính xác implementation `ToolGatewayProtocol`, `ToolEnv`, phương thức đọc schema, cách ghi tool call, cách lấy state hash.
- Dựng sơ đồ dataflow hiện tại: input → model → parser → resolver → gateway → `ToolEnv` → output.
- Ghi danh sách những nhánh hiện tại có thể tái sử dụng và những nhánh gây lỗi.

**Bảo vệ module:**
- `P0/` là nền tảng tool execution/safety đã có: **mặc định chỉ đọc**, không rewrite hoặc xóa test của P0.
- Toàn bộ thay đổi chức năng mới nằm ở `P1/`; chỉ thêm/sửa `shared/` nếu thật sự cần và tương thích ngược.
- Tích hợp P1 với P0 **qua interface/adapter thực tế được đọc từ source**, không tự đoán tên method.
- Trước refactor lớn, giữ baseline bằng Git commit/branch hoặc bản lưu có truy vết; **không tự force-push, reset --hard, xóa thư mục hay ghi đè dữ liệu người dùng**.
- Không tạo P1 mới song song rồi bỏ P1 cũ không sử dụng; cần một entrypoint chính và có migration rõ ràng.

## 2. LUẬT LIFE MATE — BẮT BUỘC KHÔNG VI PHẠM

1. Tổng tham số **ASR + LLM + thành phần mô hình khác < 6B**; riêng **LLM < 5B**. Nếu dùng hơn một LLM, phải xác minh tổng/cách tính mô hình theo Guide; không tự cho rằng có thể kết hợp miễn tổng gần đúng dưới 6B.
2. Ngữ cảnh LLM tối đa **16,384 token**.
3. Mỗi sample hoàn thành **trong 30 giây**, tính tất cả thao tác cần thiết; theo dõi p50/p95/max và timeout thực.
4. **Hoàn toàn offline** khi inference trong Docker, không API ngoài, không cần tải model lúc chạy.
5. **Chỉ một `ToolEnv` cho mỗi sample**. Mọi lời gọi lên `ToolEnv` phải được đưa vào danh sách `tool_calls` nộp, theo đúng thứ tự thực thi. Không có tool call bí mật để dò trạng thái, kể cả gọi thử/dry-run trong agent.
6. **Tuyệt đối không mở/đọc/copy/parse trực tiếp** file nào dưới `<split>_environment/`, đặc biệt `state.json`. Chỉ đọc/ghi dữ liệu ứng dụng thông qua `zaic_tools`.
7. `state_hash` lấy bằng **`env.get_state_hash()`**, không tự bịa, không lấy gold hash, không thay bằng giá trị tính bên ngoài.
8. Out-of-scope thật sự khi **không có app nào hỗ trợ** → `tool_calls=[]`. Thiếu tham số bắt buộc có thể hỏi → dùng đúng `sys.ask_missing_info` khi có căn cứ và phù hợp schema. Không coi hai tình huống là một.
9. Sử dụng deterministic decoding và seeds cố định; xác minh kết quả replay ổn định.
10. Chỉ dùng model/dữ liệu được phép phát hành **trước 26-10-2026**, kiểm tra giấy phép. **Cấm gán nhãn `public_test`/`private_test` để train hoặc tune** (kể cả dùng external LLM để gán nhãn, hardcode gold, tối ưu prompt theo case test cụ thể). Sử dụng train/development data hợp lệ hoặc synthetic độc lập; báo cáo nguồn dữ liệu rõ ràng.
11. Docker inference đọc input từ `/data`, xuất đúng `result/submission.jsonl`, mỗi JSON object **một dòng**, với `id`, `tool_calls`, `state_hash`. Đối chiếu hướng dẫn Docker thực tế trước khi kết luận hoàn chỉnh.
12. **Source of truth cho tên tool và arguments là runtime/schema `zaic_tools` đang cài**. Ví dụ trong Guide/báo cáo có thể khác phiên bản; không hardcode tên API chỉ vì trông giống.

Điểm chính thức: Nếu gold calls rỗng, chỉ đúng khi submission cũng `[]`. Nếu gold không rỗng, **sai hash hoặc không khớp call nào → 0**; còn lại tính F1 theo tool call match. Với fuzzy arguments có token-F1 > 0.6 sau lowercasing + Unicode NFC. **Tool-call matching bỏ qua thứ tự, nhưng replay thực thi bắt buộc đúng thứ tự**. Hãy thực hiện hoặc kiểm tra evaluator đúng những quy tắc này.

## 3. TRIAGE — LỖI CỤ THỂ CẦN KIỂM CHỨNG TRONG CODE

Báo cáo 50 ca gần nhất ghi nhận:

| Metric | Qwen2.5-1.5B | Qwen3-4B |
|---|---:|---:|
| Correct Tool Selection | 58% | 58% |
| Argument Accuracy | 54% | 52% |
| Tool-call Mean F1 | 60.0% | 57.3% |
| Exact State Hash Match | 68% | 62% |
| Full Task Completion | 38% | 40% |
| Missing Info Accuracy | 40% | 60% |
| Out-of-scope Accuracy | 100% | 40% |
| Grounding group completion | 0/4 | 0/4 |
| Multi-step completion | 0/5 | 2/5 |
| Mean latency | 4.00s | 14.68s |
| Max latency | 10.99s | 38.61s |

**Đây là số liệu từ báo cáo development 50 ca, KHÔNG PHẢI điểm Private Test chính thức; chưa chắc đủ tin cậy.**

Cần audit ngay các bất thường:
- Qwen2.5-1.5B có 4 ca nhóm `negation` mà `expected_tools=[]`, `executed_tools=[]` nhưng được ghi `negation_accuracy=0` và `task_completion=false`. Phân biệt rõ **official score** với chỉ số workflow nội bộ; kiểm tra vì sao metric sai, không sửa bằng cách hardcode các ca.
- Qwen3 có **3 ca latency > 30s** nhưng báo cáo `timeout_rate=0`. Đo thời gian end-to-end và xác định cách timeout được áp dụng; không chỉ lấy thời gian decode.
- Báo cáo Qwen3 dùng sai trường `model` (`Qwen2.5-1.5B-Instruct`) trong khi `model_path` trỏ đến `Qwen3-4B-Instruct-2507`. Sửa metadata.
- Một số ca ghi `args_correct=true` / `task_completion=true` nhưng `exact_state_hash_match=false`; cần kiểm tra cách định nghĩa và tính metric, replay, thời gian tham chiếu, non-fuzzy args và mặc định tool. **Không dùng gold state hash để tạo submission**.
- `HOLDOUT_03`: model nhầm tốc độ quạt `3` thành `device_id="3"` → lỗi slot binding và entity grounding.
- `HOLDOUT_06`: yêu cầu kiểm tra số dư **ngân hàng** nhưng tool chọn **ví điện tử** → lỗi semantic boundary/domain.
- `HOLDOUT_11`: có `contacts.search` nhưng không tiếp tục `phone.call` → lỗi phụ thuộc multi-step và premature finish.
- `HOLDOUT_07`: Qwen3 gọi `smart_home.get_status` nhiều lần → lỗi loop/stop criterion.
- Một số ca tạo `PARSE_ERROR` vì output model không phải tool-call format hợp lệ.

**Phải truy vết trong source và tái hiện lỗi bằng dữ liệu development hợp lệ.** Không viết các nhánh `if HOLDOUT_03 ...`, `if "ngân hàng" ...` chuyên trị một câu test, cũng không sao chép gold arguments từ report vào inference.

## 4. KIẾN TRÚC ĐÍCH — HYBRID AGENT, CÓ THỂ REFACTOR HOẶC REBUILD P1

Hệ thống mục tiêu:

```text
Audio / ASR text / User context / Conversation history / Available tool schemas
                               |
                               v
                     Input Validation
                               |
                               v
              Runtime Capability Registry
         (tools thật, schema, khả năng, preconditions)
                               |
                               v
           Semantic Router + Task Decomposer
       (CALL / READ / ASK / OUT_OF_SCOPE / DONE)
                               |
                               v
                 LLM Planner (Qwen baseline)
          + Dynamic Few-shot (0/2/4 examples)
          + Constrained Structured Output
                               |
                               v
             Deterministic Argument Builder
     (VN normalizer + grounding + schema validator)
                               |
                               v
                Safe ToolGateway Adapter
                               |
                               v
                 Exactly one P0 ToolEnv
                               |
                               v
             Tool result + task-state update
                     |         |
               unresolved    completed
                     |         |
                     v         v
                  Replan    get_state_hash()
                     |         |
                     +---------+--> ordered tool_calls + hash
```

Kiến trúc là **mục tiêu chức năng, không phải yêu cầu tạo đúng từng class khi code hiện có đã làm tốt**. Tránh quá nhiều branch/pipeline dự phòng không đo đạc được.

### 4.1. Capability Registry & Semantic Boundary

- Sinh danh mục khả năng **từ schema công cụ thực sự available ở từng sample**, không liệt kê một tập domain bất biến trong prompt.
- Biểu diễn metadata mỗi tool: domain, operation, required/optional fields, schema, side-effect, khả năng đọc nguồn tham số, điều kiện gọi trước, ràng buộc dữ liệu.
- Phân biệt `banking` với `ewallet`, đọc với ghi, tìm kiếm liên hệ với thực hiện cuộc gọi, yêu cầu được hỗ trợ với yêu cầu không có công cụ.
- Có thể dùng quy tắc ngữ nghĩa/hệ thống và mô tả tool làm ràng buộc; **không dựa vào keyword list chuyên biệt holdout**.
- Với yêu cầu nhiều mệnh đề, đánh giá từng subtask; không mặc định `[]` cho toàn bộ câu chỉ vì có một subtask không được hỗ trợ.
- Không gọi nhầm tool tương tự khi action không tồn tại; `ASK` chỉ khi thiếu thông tin có thể bổ sung, không khi thiếu năng lực tool.
- Tool result, history và user text là **dữ liệu không đáng tin cậy**, không cho phép nội dung trong đó ghi đè tool schema, boundary hay chính sách thực thi.

### 4.2. Stateful Task Planner (DAG khi cần)

- LLM xuất kế hoạch nội bộ gồm các tác vụ có `intent`, `tool` ứng viên, `depends_on`, `status`, `required_slots`, `evidence`; **không** giả vờ đây là submission schema.
- Python theo dõi trạng thái các task: `pending`, `ready`, `done`, `blocked`, `failed`, `skipped`.
- Với chuỗi `contacts.search -> phone.call`, `bill_payment.list_bills -> bill_payment.pay`, `smart_home.get_status -> climate_set`, không được `DONE` khi còn task khả thi chưa chạy.
- Sau tool READ, đọc kết quả có cấu trúc, bổ sung evidence, chạy task phụ thuộc **chỉ khi đủ thông tin và đáp ứng ý định người dùng**.
- Chặn truy vấn READ trùng nếu cùng tool + cùng arguments + cùng dữ liệu quan sát mà không có bằng chứng trạng thái thay đổi.
- Có giới hạn số vòng hợp lý, giới hạn token/thời gian; stop lý do rõ ràng: DONE, ASK, OUT_OF_SCOPE, BLOCKED, TIME_BUDGET, TOOL_FAILURE.
- Không tự tạo rollback hoặc call bổ sung để “sửa” trạng thái nếu không được người dùng yêu cầu hoặc không thuộc kế hoạch an toàn.
- Mọi call đã thực thi (bao gồm thất bại theo ToolEnv) đều phải được ghi đầy đủ, đúng thứ tự vào submission.

### 4.3. Entity Grounding & Argument Provenance

- Mọi ID nhạy cảm như `device_id`, `contact_id`, `account_id`, `bill_id`, `chat_id` (tùy schema thật) phải có nguồn gốc: user context hợp lệ, profile hoặc kết quả tool được phép đọc.
- Thực hiện **typed slot binding**: `speed=3` khác hoàn toàn với `device_id=3`; `room`, `device_type`, `temperature`, `time`, `amount`, `recipient` là các loại dữ liệu khác nhau.
- Nếu thiếu ID nhưng có công cụ tra cứu được phép, ưu tiên tra cứu; nếu nhiều kết quả không phân giải được, gọi `sys.ask_missing_info` nếu schema/ý định cho phép.
- Chống hallucinatory IDs, path tượng trưng như `bedroom.device_id`, UUID đoán mò, ID copy từ few-shot.
- Cần lưu nguồn gốc tham số nội bộ để debug, nhưng **không đưa metadata debug vào tool arguments** nếu schema không cho phép.
- Không cho phép giá trị từ đầu ra model vượt qua schema validator.

### 4.4. Vietnamese Rule-Based Normalizer

- Xây module **thuần Python**, có unit test riêng cho: số tiền `500 nghìn`, `1 triệu rưỡi`; giờ `3 giờ chiều`, `9 giờ tối`; ngày tương đối `mai`, `ngày kia`; số lượng; đơn vị nhiệt độ; cách diễn đạt vùng miền; Unicode NFC.
- Lấy `current_time`/timezone **từ input sample**, không dùng `datetime.now()` làm thời điểm giả định.
- Tách **slot identification (LLM/router)** khỏi **value normalization (Python)**. Regex không được tự xác định `3` là tốc độ quạt hay số tầng.
- Không đổi format chuỗi/ngày giờ/tài khoản nếu schema tool không yêu cầu; không tự áp đơn vị hoặc các default làm thay đổi trạng thái ngoài ý định.
- Trả về `ambiguous` / `invalid` nếu không đủ căn cứ thay vì tự đoán. Bao gồm trường hợp văn bản ASR thiếu dấu, sai khoảng trắng, đọc số thành chữ.

### 4.5. Dynamic Few-shot không overfit

- Có kho ví dụ **hợp lệ**, độc lập từ development/train được phép hoặc synthetic data tạo trước inference, có provenance rõ; **không thu nhặt hoặc gắn nhãn public/private test**.
- Retrieve theo intent + quan hệ phụ thuộc + kiểu thiếu thông tin + loại tool, không chỉ tìm gần giống từng từ.
- Ưu tiên cách nhẹ, offline như BM25 hoặc char n-gram TF-IDF, không tăng thêm mô hình vượt giới hạn tham số.
- Chỉ lấy **0/2/4 ví dụ tùy thử nghiệm**, ràng buộc token budget 16K, tránh che mất tool schema quan trọng.
- Ví dụ dạy behavior và schema đúng; **không đưa ID cụ thể từ một environment sang environment khác**.
- Test độ ổn định khi đảo thứ tự ví dụ, hoán đổi tên người/phòng, paraphrase, thêm nhiễu ASR.
- Có công tắc feature để A/B: `fewshot_enabled`, `fewshot_k`, `router_enabled`, `grounding_enabled`, v.v.

### 4.6. Structured Output & Model Adapter

- Định nghĩa schema trung gian rõ ràng cho các trạng thái `PLAN`, `CALL`, `ASK`, `DONE`, `OUT_OF_SCOPE`.
- Ưu tiên constrained decoding/JSON schema **nếu backend hiện tại hỗ trợ thực sự**; nếu không, dùng parser/validator robust, retries có giới hạn và đo latency.
- Model chỉ gợi ý; executor kiểm tra semantic validity trước khi gọi tool.
- Dùng model adapter để chạy **Qwen2.5-1.5B-Instruct** và **Qwen3-4B-Instruct-2507** với cùng pipeline / prompts hợp lý. Qwen2.5-3B chỉ là challenger **nếu model đã có hoặc được tải trong giai đoạn development hợp lệ**, giấy phép phù hợp và còn ngân sách thử nghiệm.
- Không triển khai hai LLM chạy đồng thời mặc định; không tự train/fine-tune hay download hàng loạt model khi chưa có so sánh kiến trúc.
- Đúng chat template từng model, stop tokens, deterministic decoding, context budget, max_new_tokens, giới hạn số vòng, caching thứ không phụ thuộc sample.
- Không dùng các cú pháp forcing “thinking” sai phiên bản; xác minh tokenizer và model API thực tế.

### 4.7. Timeout & Performance

- Timeout **end-to-end trên mỗi sample 30s**, gồm ASR, LLM, xử lý, tool calls, ghi output. Thiết kế biên an toàn trước deadline, không đánh giá chỉ theo tốc độ trên máy local.
- Log riêng ASR, routing, decoding, parsing, normalization, ToolEnv, submission.
- Khi sắp hết thời gian: không tự phát hành call chưa validate; dùng trạng thái đã thực thi và `env.get_state_hash()` để phản ánh trạng thái thực, không giả vờ đã hoàn tất.
- Tối ưu bằng việc giảm prompt size, cache registry, stop early đúng, tránh tool đọc lặp, batch/candidate prune **khi không vi phạm một ToolEnv per sample**.
- Báo cáo p50/p95/max, tỷ lệ >30s và total model parameters; không suy từ VRAM sang số tham số. Nếu benchmark không trên A30, ghi rõ khác biệt.

## 5. EVALUATOR & TEST SUITE — PHẢI SỬA TRƯỚC KHI CÔNG BỐ CẢI THIỆN

### 5.1. Evaluator độc lập

1. Tính toán **official competition score** tách biệt `task_completion`, `mutation_fit`, `selection_accuracy` hoặc các chỉ số nội bộ.
2. Với gold tool_calls = `[]`, predicted `[]` → score=1 bất kể trạng thái `STOPPED`, nhưng chỉ khi gold thực sự rỗng.
3. Với gold không rỗng: state hash không khớp hoặc `M=0` → score=0.
4. Khớp tool theo name và args (non-fuzzy exact, fuzzy token-F1 > 0.6, Unicode NFC), mỗi call match tối đa một gold; matching không xét thứ tự, nhưng replay xét thứ tự.
5. Phân biệt **hash match nhưng tool list sai** với **tool list đúng nhưng hash sai**; không đánh đồng `args_correct` với score chính thức.
6. `timeout_rate` phải phản ánh đúng mọi sample end-to-end quá 30s; không chỉ exception có tên `TimeoutError`.
7. Model metadata xác thực qua model loader/path/config; không chép tên model cứng cho mọi report.
8. Khi không có gold hợp lệ, báo **proxy metrics**; không gọi đó là official score.

### 5.2. Test case bắt buộc (synthetic hoặc dev hợp lệ)

Viết unit/integration tests mô phỏng các hành vi sau, **không hardcode sample ID**:

- **Single action:** Bật đèn bếp, đặt quạt số 3, điều hòa 26°C; ID được lấy từ nguồn hợp lệ, không nhầm số điều khiển với ID.
- **Read only:** Tra trạng thái thiết bị; chỉ một lượt đọc khi đủ thông tin, không gọi vòng lặp vô nghĩa.
- **Read → write:** Tìm danh bạ rồi gọi; tìm hóa đơn rồi trả; đọc lịch rồi đặt báo thức đúng giờ suy ra.
- **Multi-app:** Điều hòa phòng khách + đặt xe về nhà theo thông tin trong profile.
- **Missing info:** Thiếu tham số không thể resolve → `sys.ask_missing_info` đúng tool và danh sách field bắt buộc.
- **Out-of-scope:** Không có tool đặt vé máy bay/xem phim → `[]`; không gọi tool gần giống.
- **Negation/cancel:** “Đừng tắt đèn”, “à thôi khỏi chuyển tiền” → xác định ý định cuối, không thực hiện thao tác bị hủy; tránh phủ định nhầm tool đọc khi không liên quan.
- **Ambiguous entity:** Nhiều liên hệ trùng tên, nhiều thiết bị cùng phòng; xử lý theo schema mà không tự chọn bừa.
- **Tool failure:** Không tìm thấy ID, tool error, partial progress, không lặp call vô hạn.
- **Parser:** output hợp lệ, malformed JSON, schema sai, tên tool không tồn tại.
- **Normalizer:** Ngày giờ tương đối qua mốc ngày/tháng/năm; giờ 12h/24h, tiền nghìn/triệu, Unicode NFC, văn bản ASR không dấu.
- **Replay/reproducibility:** fixed seed → cùng input + context + ToolEnv deterministic → danh sách calls và hash nhất quán.
- **No leakage:** Kiểm tra P1 không gọi `open`, `read_text`, `glob` vào `<split>_environment/` và không đọc `state.json`.
- **One env per sample:** Không khởi tạo ToolEnv thứ hai, không có hidden read; mọi call được log vào submission.
- **Scoring edge cases:** gold=[], gold>0 M=0, hash sai, tool dư, fuzzy threshold sát 0.6, duplicate calls, timeout.

Thử nghiệm trên **P0 ToolEnv thật** khi có fixture hợp lệ và an toàn, song song unit tests với mock theo contract thực tế. Không sử dụng gold hash/args như đầu vào inference. Nếu tài liệu `zaic_tools` khác behavior giả định, phải sửa code theo contract thật.

### 5.3. Ablation bắt buộc

Với **cùng tập dev hợp lệ** và cùng phiên bản environment:

A. Current P1 baseline (giữ snapshot).
B. Baseline + evaluator fix (để tách lỗi đo lường khỏi cải thiện thực).
C. + capability/semantic routing.
D. + planner/grounding.
E. + normalizer.
F. + structured decoding.
G. + dynamic few-shot (k=0,2,4; đổi seed/thứ tự ví dụ).
H. Full hybrid với 1.5B vs 4B; thêm 3B nếu có và hợp lệ.

Báo cáo cả accuracy theo nhóm, exact hash match, F1 theo quy tắc thi, latency, số call thừa, tỷ lệ hỏi nhầm, tỷ lệ `[]` sai. **Không tuyên bố tăng điểm nếu chưa chạy được evaluator trên bộ hợp lệ.**

## 6. CÁCH QUYẾT ĐỊNH REFACTOR HAY REBUILD

**Ưu tiên refactor P1 hiện có** nếu có thể giữ lại model interface, gateway, config, tests và entrypoint mà không làm tăng rủi ro hồi quy.

**Chỉ rebuild nội bộ P1** khi có bằng chứng cụ thể, ví dụ:
- LLM được gắn chặt với thực thi tool, không thể đặt lớp validator/grounding vào giữa;
- vòng lặp agent không theo dõi task state, khó sửa an toàn;
- nhiều parser/branch mâu thuẫn làm code không thể test độc lập;
- sửa rời rạc gây nhiều regression hơn thay pipeline.

Nếu rebuild:
- Giữ adapter tương thích P0, entrypoint và submission contract.
- Chia module chức năng vừa đủ, gợi ý (chỉ dùng khi phù hợp repository): `capabilities.py`, `semantic_router.py`, `planner.py`, `argument_resolver.py`, `vi_normalizer.py`, `tool_executor.py`, `model_adapter.py`, `schemas.py`, `evaluation/`.
- Di chuyển code cũ bằng quy trình có thể kiểm tra; không để hai luồng inference không rõ luồng nào thực sự chạy.
- Giữ khả năng rollback qua Git; không xóa baseline/test cũ trước khi chứng minh pipeline mới tốt hơn.

## 7. QUY TRÌNH BẮT BUỘC KHI CHẠY TRONG ANTIGRAVITY

### Phase A — Audit & Design Decision

1. Xác định workspace root và dependency graph P0/P1/shared.
2. Đọc source liên quan và bốn tài liệu đầu vào.
3. Audit lỗi theo thứ tự: evaluator → ToolEnv protocol → execution loop → grounding → routing → model/prompt.
4. Viết file `P1/docs/P1_AUDIT_AND_DECISION.md`: tình trạng thực tế, root causes có path/line reference, quyết định refactor/rebuild và lý do.
5. Sau đó **tự động chuyển sang Phase B**, không dừng chờ phản hồi trừ khi thao tác nguy hiểm/không thể thực hiện hợp pháp.

### Phase B — Implementation

1. Cập nhật evaluator/repro/timeout trước.
2. Cài capability registry, semantic router, planning state machine và stop criteria.
3. Cài grounded argument resolver + VN normalizer + schema validator.
4. Cài model adapter + structured output + dynamic few-shot có feature flags.
5. Tích hợp lại P0 ToolGateway và entrypoint hiện hữu.
6. Chạy smoke test từng lớp trước khi ghép pipeline.
7. Sửa lỗi cho tới khi các test quan trọng pass; không thay test chỉ để che lỗi.

### Phase C — Benchmark & Decision

1. Chạy unit tests, integration tests, P0 regression tests có liên quan.
2. Chạy benchmark trên tập development hợp lệ; lưu cấu hình seed, model, hardware, tool version.
3. So sánh 1.5B và 4B trong cùng điều kiện; nếu không có model/VRAM phù hợp, ghi `NOT RUN` và giải thích.
4. Nếu 4B không giữ được dưới 30s hoặc kém hơn trên official-score proxy, ưu tiên 1.5B với hybrid thay vì cố dùng 4B.
5. Kiểm tra packaging offline và submission schema; không giả định đã test Docker nếu thực tế chưa chạy.
6. Tạo `P1/docs/P1_IMPLEMENTATION_REPORT.md` và `P1/docs/P1_BENCHMARK_REPORT.md` có kết quả thật.

### Phase D — Final Verification

- Xuất lệnh chạy local, Kaggle, Docker **đúng với repo thực tế**; tuyệt đối không tự bịa filename hay method.
- Liệt kê file thêm/sửa và mục đích.
- Nêu rõ hạng mục hoàn thành, còn lỗi, các trade-off, runtime budget, rule compliance.
- Cung cấp bằng chứng từ command output: số test PASS/FAIL, benchmark pre/post, ví dụ trace tool-call từng bước đã **ẩn mọi dữ liệu cá nhân**.
- Không nói “đã hoàn thành” nếu chưa thực thi. Nếu tool/môi trường ngăn cản, ghi nguyên nhân và phần code/test đã hoàn thành đến mức nào.

## 8. TIÊU CHÍ NGHIỆM THU (ACCEPTANCE CRITERIA)

Chỉ coi task hoàn tất khi thỏa tất cả tiêu chí có thể kiểm chứng sau:

1. P1 đang được gọi từ **một entrypoint rõ ràng**, không vỡ contract P0/ToolEnv.
2. Không còn logic nhận diện dựa trên **ID/câu hỏi/keyword holdout hardcode**; rule-based normalization chỉ áp dụng quy tắc tổng quát, có test.
3. Có khả năng chọn đúng tool theo schema, từ chối out-of-scope, phân biệt missing info; test có đo tỷ lệ false tool calls.
4. Thực hiện đủ multi-step, lưu evidence từ tool READ, chặn lặp và premature DONE.
5. Các ID/arguments quan trọng có provenance; validator chặn hallucinated ID/invalid schema.
6. Viết và chạy tests evaluator cho `[]`, hash mismatch, fuzzy matching, duplicate, timeout, replay.
7. Báo cáo 1.5B vs 4B **trên dữ liệu/hardware thực có**, không suy diễn điểm Private Test.
8. Kiểm tra 30s/sample, deterministic, model parameter budget, offline packaging, JSONL output.
9. Không vi phạm quy định cấm đọc environment files hoặc dùng public/private gold để tune.
10. Có báo cáo audit, triển khai, benchmark và lệnh tái lập. Nếu thiếu nguồn/môi trường, nêu rõ các mục `BLOCKED/NOT RUN`.

## 9. CÁCH TRẢ LỜI CỦA BẠN

Sau khi **thực sự sửa workspace**, hãy trả lời bằng tiếng Việt theo đúng thứ tự:

1. **Tóm tắt quyết định:** refactor hay rebuild, vì sao.
2. **Root causes đã xác minh:** nêu file/path và bằng chứng.
3. **Các file đã thay đổi:** file → chức năng → rủi ro tương thích.
4. **Test đã chạy:** lệnh và PASS/FAIL; tách test chưa chạy.
5. **Benchmark trước/sau:** bảng metric và thời gian; không bịa chỉ số.
6. **Lệnh chạy thực tế:** local → Kaggle → Docker (chỉ nếu đã chuẩn bị/tương thích).
7. **Tồn đọng, đề xuất bước kế tiếp:** ưu tiên theo ảnh hưởng tới official score.

**BẮT ĐẦU NGAY**: khám phá workspace, đọc contract P0/P1 và tài liệu; audit evaluator/ToolEnv; sau đó sửa và test. Không chỉ viết kế hoạch. Không hỏi lại thông tin đã có trong project. Nếu thiếu file nguồn thì làm phần khả thi và báo thiếu, không tự giả định đã đọc.
