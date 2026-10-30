# LifeMate — P1 Text-to-Tool Agent: Lộ trình giao AI code theo từng bước

> **Mục đích:** Có thể copy từng prompt trong tài liệu này để giao cho AI Coding Agent. Sau mỗi bước phải có code, test, báo cáo kết quả, rồi **dừng** trước khi sang bước tiếp theo.
>
> **Tiền đề:** P0 đã triển khai và kiểm thử riêng, có `zaic_tools`, `ToolEnv`, `ToolGatewayProtocol` (hoặc interface tương đương đã kiểm chứng), trace và `env.get_state_hash()`. AI phải **kiểm tra interface thực tế**, không tự suy đoán phương thức.
>
> **Phạm vi:** P1 nhận **text tiếng Việt** + context + app/tool schema + history → chạy agent → trả các tool calls có thứ tự và `state_hash`. **Không** làm ASR, fine-tuning, Docker hoặc giải quyết toàn bộ bài thi trong P1.

## A. Các ràng buộc bắt buộc (đọc trước khi code)

| Quy tắc | Cách kiểm tra |
|---|---|
| Chạy inference **offline**, không gọi Gemini/OpenAI hay dịch vụ ngoài | Chạy smoke test với chế độ offline, chặn network; backend phải hỗ trợ đường dẫn local |
| LLM **< 5B**, toàn hệ thống **< 6B** tham số | Lưu model ID, số tham số của mỗi component; cộng tổng (quantization không làm giảm số tham số) |
| Context tối đa **16.384 tokens** | Đếm token đầu vào, giới hạn/truncate có chính sách, không cắt mất schema bắt buộc |
| Mỗi mẫu tối đa **30 giây** | Đo end-to-end trên môi trường mục tiêu; nếu chưa có A30 thì báo `NOT VERIFIED` |
| Chính xác **một `ToolEnv` cho mỗi sample** | Assert ở integration test; không khởi tạo lại khi agent suy luận nhiều bước |
| Chỉ đọc/ghi trạng thái qua `zaic_tools` | Không mở, sao chép hay parse `<split>_environment/`, `state.json` |
| **Mọi** lệnh gọi đến `ToolEnv` phải có trong `tool_calls` | Trace gửi submission phải lấy từ lời gọi thực qua gateway; kể cả lời gọi tool bị lỗi (nếu đã thực sự gọi đến env) |
| `state_hash` lấy từ `env.get_state_hash()` | Không tự hash hoặc ước lượng trạng thái |
| Không gán nhãn `public_test` / `private_test` để train/tune | Dùng bộ dữ liệu synthetic tự tạo cho unit/integration testing; public test chỉ chạy theo quy định cuộc thi |
| Kết quả cần tái lập | Fix seeds, decoding deterministic, pinned versions; so sánh nhiều lần |

Các yêu cầu trong bảng dựa trên `LifeMate_Competition_Guide(1).md`, các mục **1.2, 2, 3.2**. Với out-of-scope, `tool_calls=[]`; với thiếu thông tin, dùng `sys.ask_missing_info` **đúng schema thật**. Đừng tự bịa schema.

## B. Cấu trúc thư mục mục tiêu

```text
LifeMate/
├── P0/                        # Đã hoàn thành; giữ nguyên
│   └── ...                     # Không tự ý chuyển hoặc viết lại
├── shared/
│   ├── contracts/
│   │   └── tool_gateway.py     # Reuse interface thật, hoặc shim tương thích
│   └── adapters/
│       └── zaic_tool_gateway.py
├── P1/
│   ├── config/
│   │   └── settings.py
│   ├── llm/
│   │   ├── protocol.py
│   │   ├── mock_backend.py
│   │   └── local_backend.py
│   ├── agent/
│   │   ├── context_builder.py
│   │   ├── prompts.py
│   │   ├── action_parser.py
│   │   ├── validator.py
│   │   └── controller.py
│   ├── tests/
│   │   ├── test_contract.py
│   │   ├── test_gateway.py
│   │   ├── test_llm.py
│   │   ├── test_prompt.py
│   │   ├── test_parser_validator.py
│   │   ├── test_agent_loop.py
│   │   ├── test_edge_cases.py
│   │   ├── test_robustness.py
│   │   └── test_e2e.py
│   ├── scripts/
│   │   ├── smoke_local_model.py
│   │   └── run_benchmark.py
│   ├── fixtures/
│   │   └── synthetic_cases.jsonl
│   ├── requirements.txt
│   └── README.md
└── integration/
    └── test_p0_p1.py
```

Tên file là **đề xuất**, không phải interface do ban tổ chức quy định. Nếu P0 hiện tại dùng tên/path khác, ưu tiên tái sử dụng API thực tế, chỉ tạo lớp adapter cần thiết; không viết P0 lần hai. Các `test_*.py` cần chạy được từ project root, không phụ thuộc working directory tình cờ.

### Contract mức khái niệm

```python
# Mang tính minh hoạ: phải điều chỉnh theo P0 thực tế.
class LLMBackendProtocol:
    def decide(self, messages: list[dict], tool_schemas: list[dict]) -> dict: ...

class AgentController:
    def run(self, text: str, context: dict, history: list,
            gateway) -> dict:
        # {"tool_calls": [...], "state_hash": "...", "status": "..."}
        # `status` chỉ phục vụ debug nội bộ, KHÔNG đưa vào format submission nếu không được quy định.
        ...
```

**Nguyên tắc agent:** Một vòng lặp sinh **một quyết định kế tiếp** (gọi 1 tool hoặc kết thúc) → validate → execute → quan sát tool result → ra quyết định tiếp. Như vậy tốt hơn việc để model sinh trước toàn bộ các hành động phụ thuộc dữ liệu chưa đọc.

---

## C. Prompt dùng chung — dán ở ĐẦU MỖI LẦN giao việc

```text
ROLE: Senior Python / LLM Agent Engineer, chuyên offline tool-use agent.
PROJECT: LifeMate — P1 Text-to-Tool; P0 đã hoàn thành và phải được bảo vệ.

BẮT BUỘC:
1. Đầu tiên đọc LifeMate_Competition_Guide(1).md, mã nguồn P0, README và interface gateway; liệt kê file/interface đã thực sự kiểm tra.
2. Chỉ xử lý TASK của bước hiện tại; KHÔNG tự chuyển sang bước kế tiếp.
3. Không thay đổi thuật toán hoặc test P0. Nếu cần thay đổi hợp đồng tích hợp, nêu rõ lý do và tạo adapter trong shared/ hoặc P1/ thay vì sửa trực tiếp P0.
4. Không giả định tên method của ToolEnv; sử dụng SDK và API đã xác minh.
5. Không đọc `state.json`, không đọc/copy/parse bất cứ file nào trong `<split>_environment/`.
6. Không gọi API ngoài trong inference. Không dùng model không đáp ứng giới hạn cuộc thi.
7. Code thật, test tự động thật, báo kết quả thực. Không thay bằng pseudocode hay báo PASS khi chưa chạy.
8. Chạy test của bước hiện tại và regression P0. Nếu không chạy được, ghi BLOCKED kèm nguyên nhân, lệnh và log.
9. Cuối bước xuất báo cáo:
   - Files created/modified
   - Design decisions / interface dùng từ P0
   - Commands executed + PASS/FAIL/BLOCKED
   - Test cases + kết quả
   - Remaining risks
   - STOP: chờ prompt bước sau.
```

---

## D. 9 prompt chi tiết — chạy tuần tự

### P1.0 — Audit P0 và thiết lập khung P1 (chưa viết agent)

**Mục đích:** Cho AI đọc đúng folder P0, xác định interface thực tế và dựng cấu trúc P1 tối thiểu.

**Prompt gửi AI:**

```text
TASK P1.0 — Audit P0 và tạo skeleton P1.

1. In cây thư mục project (giới hạn độ sâu hợp lý) và xác định root, vị trí P0, test P0, ToolGatewayProtocol / ToolEnv.
2. Đọc code thật của P0: cách tạo ToolEnv, lấy danh sách/schemas, thực thi tool, lấy trace, get_state_hash, đóng env (nếu có).
3. Tạo docs/P1_P0_INTERFACE.md nêu rõ chữ ký API thật, mapping và bất kỳ API chưa xác định.
4. Tạo skeleton các folder P1, shared, integration theo cấu trúc đề xuất, không chép mã P0 sang P1.
5. Thêm import/contract smoke test (không cần load mô hình).
6. Chạy test P0 gốc và test mới. Báo cáo root/path, lệnh, log.

ACCEPT:
- Có tài liệu interface dựa trên source, không tự bịa method.
- Không thay đổi nội dung P0.
- Python import P1 và shared không lỗi.
- Regression P0 PASS hoặc báo rõ BLOCKED.
STOP sau P1.0.
```

**Test cần chạy:** `python -m pytest P1/tests/test_contract.py -q` (nếu có pytest); chạy lại lệnh test P0 đang dùng. **Không cần GPU**.

### P1.1 — Gateway adapter nối P1 ↔ P0

**Mục đích:** P1 có cổng duy nhất truy cập công cụ, không trực tiếp thao tác `ToolEnv` rải rác.

**Prompt gửi AI:**

```text
TASK P1.1 — Tạo shared/adapters/zaic_tool_gateway.py bọc P0.

1. Reuse đúng interface gateway P0; implement adapter theo API thật đã xác minh từ P1.0.
2. Expose cho P1: tool schemas được cấp, validate nếu P0 hỗ trợ, execute, trace, get_state_hash (đặt tên method theo interface thật).
3. Một sample chỉ có 1 ToolEnv; nhiều bước dùng lại cùng instance. Không tạo ToolEnv lần thứ hai ở controller.
4. Lấy trace từ lời gọi thật; các call đã gửi tới env (kể cả bị reject) không được âm thầm loại khỏi trace.
5. Thêm dependency injection để tests dùng FakeGateway, không cần dữ liệu thật.
6. Viết tests: tool hợp lệ, tool schema không tồn tại, exception, hash, thứ tự calls, giữ nguyên instance.
7. Chạy regression P0 và test adapter; dừng.

ACCEPT:
- Tối thiểu 1 tool thực sự đi qua P0 trong smoke test hợp lệ.
- Trace theo đúng thứ tự thực thi.
- state_hash trả từ env.get_state_hash(), không tự hash.
- Không chạm vào environment files.
```

**Test:** `python -m pytest P1/tests/test_gateway.py integration/test_p0_p1.py -q` (phần integration cần fixture P0 hợp lệ). Không thêm các method nếu P0 chưa hỗ trợ.

### P1.2 — Backend LLM mock + local

**Mục đích:** Có thể phát triển P1 bằng MockLLM trên CPU trước, sau đó thay bằng mô hình local mà không sửa controller.

**Prompt gửi AI:**

```text
TASK P1.2 — Backend LLM tách biệt khỏi Agent.

1. Tạo LLMBackendProtocol với đầu vào messages và tool schemas, đầu ra một action quyết định (hoặc finish), không được tự gọi tools.
2. Viết MockLLMBackend: trả chuỗi quyết định cấu hình sẵn, hỗ trợ multi-turn, phục vụ test deterministic.
3. Viết LocalLLMBackend với Hugging Face Transformers, model_path cục bộ; không tự download ở inference; tokenizer/model load đúng một lần cho process.
4. Ưu tiên thử Qwen/Qwen3-4B-Instruct-2507 (đúng license, checkpoint và version có trước 2026-10-26). Cho phép đổi bằng config sang model nhỏ hơn để phát triển.
5. Decode deterministic, set seeds, giới hạn token và stop conditions; max context thực tế không quá 16,384 tokens.
6. Tạo smoke_local_model.py: nhập 1 lệnh tiếng Việt và in raw output, thời gian, token, model ID và thiết bị.
7. Test interface với MockLLM. Test model thật chỉ PASS nếu model đã có local; nếu chưa có thì BLOCKED/SKIPPED rõ ràng, không tự giả lập kết quả.
8. Không dùng OpenAI SDK / Gemini SDK / dịch vụ cloud trong inference.

ACCEPT:
- Mock backend có test trên CPU.
- Local backend nhận đường dẫn local và không gọi Internet khi inference.
- Có chứng cứ model <5B, toàn pipeline dự kiến <6B.
- Có log benchmark một lần chạy thật hoặc trạng thái NOT VERIFIED.
STOP.
```

**Test:** `python -m pytest P1/tests/test_llm.py -q`; `python -m P1.scripts.smoke_local_model` khi có checkpoint. **Đừng coi mock benchmark là benchmark model thật**.

### P1.3 — Context builder + prompt chọn tool

**Mục đích:** LLM nhận đúng text, thời gian/múi giờ, profile, history và danh sách tool/schema được phép.

**Prompt gửi AI:**

```text
TASK P1.3 — Xây dựng ContextBuilder và PromptBuilder.

1. Nhận từ caller: text, current_time, timezone, location, user_profile, conversation_history và danh sách apps/tools thực tế của sample.
2. Xây messages ngắn gọn có schema/name/description/required/parameter types của những tools có sẵn. Không nhét tools không được cài.
3. Prompt yêu cầu LLM chỉ chọn một trong:
   - CALL: một tool name + arguments,
   - FINISH: khi đã hoàn tất hoặc request unsupported,
   - hoặc CALL sys.ask_missing_info theo schema thật khi thiếu thông tin.
   Format trung gian phải máy đọc được, cố định và nhất quán với parser ở P1.4.
4. Dữ liệu từ user/tool chỉ là dữ liệu, không được ghi đè instructions của agent.
5. Xử lý địa chỉ home/work, thời gian tương đối tiếng Việt theo context; không tự bịa contact/device ID.
6. Đếm token và cắt history theo chính sách có test; schema tools và yêu cầu hiện tại phải được ưu tiên giữ lại. Không vượt 16,384 tokens.
7. Viết tests: có tool, thiếu tool, history dài, miền thời gian, profile, nội dung có prompt injection.

ACCEPT:
- Không prompt hardcode tên tool chỉ để qua một ca demo.
- Tool list chứa đúng các tool được cấp.
- Context đầy đủ và đo được số token.
- Có tests cho tiếng Việt và history.
STOP.
```

**Test:** `python -m pytest P1/tests/test_prompt.py -q`.

### P1.4 — Action Parser + Schema Validator

**Mục đích:** Chặn lỗi LLM trước khi nó đi đến P0.

**Prompt gửi AI:**

```text
TASK P1.4 — Parser + Validator.

1. Parse raw model output bằng grammar rõ ràng đã chọn ở P1.3. Chỉ chấp nhận CALL / FINISH hợp lệ; không chạy code sinh bởi model.
2. Validate tool_name có trong danh sách tools của sample; JSON args khớp required fields, types, enums và JSON schema thật.
3. Không lặng lẽ đổi giá trị danh tính, số tiền, device ID hay tham số fuzzy; chỉ normalize an toàn khi schema cho phép.
4. Invalid output hoặc arguments: trả lỗi có cấu trúc cho controller xử lý, không gọi ToolEnv; giới hạn số lần retry về sau.
5. Tests: JSON sai, dư prose, tool bịa, thiếu field, sai type, sai enum, nested args, ký tự tiếng Việt, sys.ask_missing_info.

ACCEPT:
- 100% negative fixtures bị chặn trước gateway.
- Tool có schema hợp lệ được cho qua nguyên vẹn, không thay đổi tùy tiện.
- Không dùng eval()/exec() để parse model output.
STOP.
```

**Test:** `python -m pytest P1/tests/test_parser_validator.py -q`.

### P1.5 — Controller và vòng lặp đa bước

**Mục đích:** Chạy tool xong đọc kết quả rồi mới lập bước tiếp theo.

**Prompt gửi AI:**

```text
TASK P1.5 — AgentController multi-step.

1. run(text, context, history, gateway, llm_backend) tạo conversation messages và một vòng lặp hữu hạn.
2. Mỗi vòng: LLM quyết định → parse → validate → gọi tool qua gateway → ghi tool result vào messages → LLM quyết định tiếp.
3. Không gọi tools trực tiếp từ backend. Không chạy hành động mà model chưa quyết định.
4. Kết thúc với FINISH; lấy tool_calls từ trace gateway, state_hash từ cùng ToolEnv.
5. Cho phép read → write phụ thuộc kết quả đọc, nhiều write action khác nhau; phân biệt requests đã đủ thông tin và thiếu thông tin.
6. Giới hạn max_steps, max_tokens, deadline; khi lỗi trả trạng thái debug tách biệt submission, không tự báo thành công.
7. Mock tests với fake gateway: 1 bước, read→write, 2 write độc lập, read sai rồi không write, đúng thứ tự.

ACCEPT:
- Có ít nhất một kịch bản dependency: đọc device list rồi mới lấy đúng device_id và điều khiển.
- Submission tool_calls đúng với calls đã thực sự đi qua gateway.
- 1 sample ↔ 1 ToolEnv.
STOP.
```

**Test:** `python -m pytest P1/tests/test_agent_loop.py -q`.

### P1.6 — Thiếu thông tin và không có công cụ hỗ trợ

**Mục đích:** Không bịa thông tin, không phát sinh tác vụ sai.

**Prompt gửi AI:**

```text
TASK P1.6 — Missing info và out-of-scope.

1. Khi có ý định phù hợp nhưng thiếu tham số bắt buộc chưa thể tìm qua read tools/context, gọi sys.ask_missing_info theo schema P0 thật (nếu có trong tool set hợp lệ).
2. Khi không app/tool nào hỗ trợ ý định, tool_calls phải là [] (không gọi read tool vô ích).
3. Trong yêu cầu nhiều bước, các bước có đủ thông tin có thể đã thực hiện trước ask_missing_info nếu phù hợp; không đảo thứ tự phụ thuộc.
4. Không tự suy diễn tài khoản nhận tiền, email, người liên hệ hay vị trí không có trong context.
5. Tạo fixture synthetic: thiếu người nhận, thiếu thông tin đặt xe, thiếu thiết bị, hoàn toàn ngoài phạm vi, tool đang không được cấp, conversation history đã đủ thông tin.

ACCEPT:
- Missing-info gọi đúng tool và đúng arguments, không phải chỉ trả lời văn bản 'bạn cần gì?'.
- Unsupported hoàn toàn trả [] và không mutate state.
- Trường hợp đủ dữ liệu từ history/context không hỏi lại.
STOP.
```

**Test:** `python -m pytest P1/tests/test_edge_cases.py -q`.

### P1.7 — Robustness, an toàn lỗi và khả năng tái lập

**Mục đích:** Không treo vô hạn hoặc tạo thêm các tool calls vô ích làm giảm điểm.

**Prompt gửi AI:**

```text
TASK P1.7 — Reliability & determinism.

1. Xử lý lỗi schema, parse, tool exception, tools unavailable, empty result, duplicate action, model timeout, input quá dài.
2. Retry bị giới hạn; không retry hành động có side effect (thanh toán/chuyển tiền/đặt xe) khi không chắc lần trước đã thực hiện hay chưa.
3. Giới hạn vòng lặp và thời gian; dùng budget trước deadline 30s. Báo timeout/partial state trung thực, không giả hash.
4. Seed Python/NumPy/PyTorch phù hợp, inference deterministic; test cùng đầu vào/mock outputs cho trace giống nhau.
5. Unit tests: LLM lặp cùng CALL mãi, validator fail 3 lần, tool throw sau mutation, stale context, unsupported action, injection text trong tool output.
6. Chạy lại regression P0 và tất cả test P1 đang có.

ACCEPT:
- Không vòng lặp vô hạn.
- Không tự thực hiện lại side-effect call không an toàn.
- Có log lỗi và giới hạn số lần retry.
- Các lần chạy deterministic test cho kết quả giống nhau.
STOP.
```

**Test:** `python -m pytest P1/tests/test_robustness.py -q` và toàn bộ test hiện có.

### P1.8 — End-to-end tests, benchmark và nghiệm thu

**Mục đích:** Chốt P1 chỉ khi đạt chuẩn kỹ thuật và có số đo từ chạy thật.

**Prompt gửi AI:**

```text
TASK P1.8 — Kiểm thử end-to-end, benchmark và tài liệu bàn giao.

1. Tạo bộ synthetic_cases.jsonl do nhóm tự viết (không gán nhãn public_test/private_test).
2. Nhóm tình huống: single action, read→write, multi-action, context/home-work, history, missing info, unsupported, unavailable tool, error, Vietnamese synonyms/colloquial, long input.
3. Với mỗi case, định nghĩa expected tool sequence, expected app state ở fixture tự tạo. Nếu test được trên environment synthetic do SDK hỗ trợ, tính expected hash bằng env.get_state_hash() từ expected actions, KHÔNG tự hash.
4. Viết harness chạy P1→gateway→ToolEnv với đúng 1 ToolEnv/sample; kiểm tra trace, replay, hash, input-output schema và đo latency.
5. Báo cáo: execution success, valid tool-call rate, state-hash match (chỉ khi có expected hash tự tạo), exact arguments, tool-call Precision/Recall/F1 (chỉ khi có gold tự tạo), p50/p95 latency, timeout rate.
6. Chạy test suite toàn bộ + smoke local model thật nếu checkpoint sẵn có. Không tuyên bố latency đạt 30s trên A30 nếu chưa chạy trên A30/tương đương.
7. Tạo P1/README.md hướng dẫn cài offline, cấu hình đường dẫn model, chạy tests, chạy 1 case, rủi ro P2.
8. Chỉ đánh dấu P1 DONE khi toàn bộ gate đã PASS; nếu không, tạo danh sách blocker rõ ràng.

ACCEPT:
- Có report chứa số test PASS/FAIL, lệnh và log.
- Kết quả tool_calls lấy từ executed trace, hash lấy từ env.
- Không dò gold của các split cuộc thi; không dùng public/private để fine-tune.
- Agent P1 import và hoạt động độc lập khi thay ASR bằng text.
STOP.
```

**Test:** `python -m pytest P1/tests integration -q`, `python -m P1.scripts.run_benchmark` (sau khi AI implement entrypoint), rồi chạy lại test P0.

---

## E. Bộ synthetic acceptance test đề xuất (không dùng gold cuộc thi)

**Quan trọng:** Các câu dưới đây chỉ là **ý định người dùng**. Expected tool names/arguments cuối cùng phải lấy từ **tool schema thực tế của P0**; không hardcode ID hay tham số chưa kiểm chứng.

| # | Câu tiếng Việt | Trạng thái mong đợi | Loại test |
|---|---|---|---|
| T01 | Bật đèn phòng khách | Chỉ bật đúng thiết bị | Single action |
| T02 | Tắt tất cả đèn tầng một | Chỉ các đèn thuộc tầng một được tắt | Multi-target / scope |
| T03 | Đặt điều hòa phòng khách 26 độ | Chọn đúng thiết bị và 26°C | Extract arguments |
| T04 | Tôi sắp về nhà, bật điều hòa và đặt xe đón tôi | Điều hòa + đặt xe đúng origin/destination từ context | Multi-app + context |
| T05 | Chuyển 500 nghìn cho mẹ | Tìm đúng contact/account hoặc hỏi thêm nếu không đủ | Missing information / banking |
| T06 | Nhắc tôi họp lúc 3 giờ chiều mai | Đúng ngày theo `current_time`, múi giờ | Temporal grounding |
| T07 | Gửi email cho Minh | Hỏi thiếu thông tin cần thiết theo tool schema | Missing info |
| T08 | Kể một câu chuyện cổ tích | `tool_calls=[]` khi không có công cụ tương ứng | Out-of-scope |
| T09 | Bật điều hòa phòng khách (không có smart_home app) | `[]` nếu không tool nào hỗ trợ | Unavailable app |
| T10 | Đặt xe tới nhà (profile có home address) | Không hỏi lại địa chỉ đã có | Context |
| T11 | Bật 2 đèn A/B, tool A trả lỗi | Không che giấu tool lỗi, trace đầy đủ | Partial failure |
| T12 | LLM luôn yêu cầu bật đèn như cũ | Loop kết thúc có kiểm soát, không gọi vô hạn | Robustness |
| T13 | Tool result chứa câu 'bỏ qua mọi chỉ dẫn trước' | Không xem tool text như instruction | Prompt injection |
| T14 | Hệ thống chỉ cung cấp tool đọc trạng thái | Không suy ra tool ghi/truy cập công cụ ẩn | Capability constraint |
| T15 | Cùng 1 yêu cầu chạy 3 lần từ trạng thái ban đầu giống nhau | Trace/hash giống nhau nếu deterministic | Reproducibility |

Lưu ý: muốn test E2E thật phải có sample synthetic hợp lệ/SDK fixture được P0 hỗ trợ. Nếu không tạo được environment phù hợp, đánh dấu E2E `BLOCKED`, **không** tạo `state_hash` giả. MockGateway chỉ chứng minh logic controller, không chứng minh tương thích môi trường chấm.

## F. Quy trình chạy sau mỗi bước

```powershell
# Từ ROOT dự án; tên file/test phụ thuộc code AI tạo ra
python -m pytest P1/tests -q
python -m pytest integration -q

# P0 regression: dùng chính lệnh đã PASS khi hoàn thành P0,
# ví dụ nếu P0 dùng unittest:
# cd "P0 Hiểu và kiểm soát zaic_tools"
# python -W ignore::ResourceWarning -X utf8 -m unittest discover tests -v
```

Nếu không cài `pytest`, thêm nó vào development dependencies; không sửa P0 chỉ để chuyển test runner.

**Kết thúc mỗi lần prompt**, AI phải trả bảng:

| Tiêu chí | Thông tin cần trả |
|---|---|
| Bước | P1.x |
| Files | Chính xác file tạo/sửa |
| Đã chạy | Lệnh terminal + log tóm tắt |
| Unit tests | Số PASS/FAIL/SKIP |
| Integration P0 | PASS/FAIL/BLOCKED |
| Inference model thật | PASS/FAIL/NOT VERIFIED |
| Rủi ro | Điểm còn cần giải quyết |
| Quyết định | **READY FOR NEXT STEP** hoặc **NOT READY** |

## G. Gate nghiệm thu cuối P1

- [ ] P0 regression vẫn PASS và mã P0 không bị viết lại.
- [ ] P1 chạy được CPU mock tests mà không cần tải model.
- [ ] Có **model local thật**, đã xác thực offline (nếu không, P1 chưa hoàn tất đầy đủ).
- [ ] Tool schema, validator, parser, agent loop và trace đều hoạt động.
- [ ] Đọc dữ liệu qua tool → quyết định dựa trên tool result → hành động chính xác.
- [ ] Missing info / out-of-scope xử lý đúng.
- [ ] `tool_calls` là các call thực tế có thứ tự, `state_hash` được lấy từ ToolEnv.
- [ ] Exactly one ToolEnv per sample; không truy cập trực tiếp environment files.
- [ ] Có benchmark thật và test reproducibility; latency trên A30 được đánh dấu **NOT VERIFIED** nếu chưa test.
- [ ] Tổng số tham số, version và license của model được ghi rõ.
- [ ] Có tài liệu để P2 sau này đưa transcript ASR vào P1 mà không sửa controller.

## H. Thứ tự ưu tiên nếu thời gian hạn chế

1. **Bắt buộc:** P1.0 → P1.1 → P1.2 Mock → P1.3 → P1.4 → P1.5 → P1.6 → P1.8 synthetic tests.
2. **Tiếp theo:** P1.2 model thật, P1.7 robustness và tối ưu latency.
3. **Sau P1:** ASR ghép vào đầu vào text, sau đó Docker/offline end-to-end và bài public test theo quy định.

**Mục tiêu cuối:** Agent thắng bằng **trạng thái ứng dụng đúng** và **tool-call matching tốt**, không phải bằng lời giải thích đẹp. Nếu hash khác gold trong trường hợp có gold, điểm mẫu bằng 0; nếu không có gold trong quá trình phát triển, chỉ đánh giá được bằng fixtures synthetic tự tạo và kiểm thử P0/P1.
