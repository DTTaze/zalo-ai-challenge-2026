# LifeMate — Lộ trình triển khai P0 và đánh giá kết quả

> **Giai đoạn:** P0 — Khảo sát, kiểm chứng và kiểm soát `zaic_tools`  
> **Mục tiêu:** Xác nhận có thể sử dụng SDK đúng quy định, thực thi các lời gọi công cụ hợp lệ, ghi trace đầy đủ, lấy `state_hash` và kiểm chứng khả năng replay trước khi xây dựng LLM Agent.  
> **Đối tượng:** Người phát triển chủ yếu sử dụng AI Coding Agent (như Antigravity) để đọc dự án, sinh code, chạy test và báo cáo kết quả.  
> **Trạng thái ban đầu:** **CHƯA KIỂM CHỨNG** — các chỉ tiêu và test dưới đây là **đề xuất nghiệm thu**, không phải kết quả chạy thực tế hoặc tiêu chuẩn chấm chính thức.

---

## 1. Phạm vi và nguyên tắc của P0

P0 tập trung vào **cách hệ thống tương tác với môi trường và công cụ**, chưa tập trung vào khả năng hiểu tiếng Việt của LLM hay nhận dạng giọng nói.

**Trong phạm vi P0:**
- Khảo sát SDK, tool, schema, tham số, phản hồi, các thao tác đọc/ghi.
- Khởi tạo và sử dụng `ToolEnv` theo đúng tài liệu.
- Gọi công cụ thật trong môi trường phát triển/mẫu được phép.
- Kiểm tra lỗi, ghi lại lời gọi đã thực thi và kết quả.
- Lấy `state_hash` từ API SDK và kiểm chứng replay nếu môi trường hỗ trợ.

**Ngoài phạm vi P0:**
- ASR, nhận diện giọng nói, fine-tuning.
- Xây dựng LLM lập kế hoạch hoặc chọn tool từ câu tiếng Việt.
- UI, database phụ trợ không cần thiết cho phép thử SDK.
- Đo điểm số cuộc thi hoặc tuyên bố hệ thống đã giải được yêu cầu người dùng chỉ vì có hash.

### Những quy tắc bắt buộc cần kiểm tra với tài liệu gốc

1. **Không** đọc trực tiếp `state.json` hoặc nội dung của `<split>_environment/`; chỉ truy cập trạng thái qua `zaic_tools` và các API hợp lệ.
2. Sử dụng **đúng một `ToolEnv` cho mỗi mẫu** theo yêu cầu tài liệu cuộc thi.
3. Không bịa tool, schema, ID, tham số hoặc kết quả chạy; phải đối chiếu SDK thật.
4. Log và xuất **mọi lời gọi công cụ thực tế**, bao gồm lời gọi đọc, ghi và những lời gọi có lỗi nếu định dạng submission/SDK yêu cầu ghi nhận.
5. Không làm thay đổi môi trường test chính thức ngoài luồng được cho phép; các phép thử ghi phải dùng môi trường phát triển hoặc mẫu được phép.
6. Không dùng `public_test`/`private_test` để tự gán nhãn huấn luyện hoặc tinh chỉnh trái quy định.
7. Chỉ dùng `env.get_state_hash()` khi SDK thực sự cung cấp đúng API này; kiểm tra cách gọi và điều kiện sử dụng từ tài liệu thật.

> **Nguồn định hướng:** `LifeMate_Phan_Tich_Tu_Phan_4.md`, đặc biệt phần 4, 6 và 7. Quy định và API cụ thể phải được đối chiếu lại với `LifeMate_Competition_Guide(1).md` và SDK thực tế.

---

## 2. Sơ đồ tiến trình P0

```mermaid
flowchart TD
    A["P0.1 — SDK Audit<br/>Tool catalog + JSON schema"] --> B{"Audit đủ căn cứ?"}
    B -- Không --> A
    B -- Có --> C["P0.2 — Smoke Test<br/>ToolEnv + đọc an toàn + state_hash"]
    C --> D{"Khởi tạo và gọi SDK hợp lệ?"}
    D -- Không --> C
    D -- Có --> E["P0.3 — Tool Execution<br/>Read / Write / Trace"]
    E --> F{"Thao tác đúng và log đủ?"}
    F -- Không --> E
    F -- Có --> G["P0.4 — Replay<br/>Tái lập + đối chiếu state_hash"]
    G --> H{"Replay xác minh được?"}
    H -- Không --> G
    H -- Có --> I["P0.5 — Negative Tests<br/>Sai schema / tham số / trạng thái"]
    I --> J{"Tất cả điều kiện nghiệm thu P0 đạt?"}
    J -- Không --> K["Fix lỗi / ghi blocker / test lại"]
    K --> I
    J -- Có --> L["P0 PASS → bắt đầu P1 Text-to-Tool"]
```

**Nguyên tắc vận hành:** Không cho AI tự triển khai giai đoạn tiếp theo khi giai đoạn hiện tại chưa có bằng chứng test rõ ràng.

---

## 3. Lộ trình chi tiết từng giai đoạn

### P0.1 — Khảo sát SDK và lập danh mục công cụ

**Mục tiêu:** Hiểu chính xác SDK hỗ trợ gì và giới hạn từng tool trước khi viết logic gọi tool.

**Công việc giao AI:**
1. Đọc tài liệu cuộc thi, README, ví dụ và mã nguồn SDK có sẵn trong workspace.
2. Xác định API import, khởi tạo `ToolEnv`, gọi tool, lấy trạng thái/hash và replay.
3. Liệt kê toàn bộ tool có thể truy xuất hợp lệ trong phạm vi SDK được cấp.
4. Trích xuất hoặc mô tả đúng schema đầu vào/đầu ra, trường bắt buộc, kiểu dữ liệu, enum, ID, ràng buộc và side effects.
5. Phân loại công cụ **read-only**, **write/mutating** và trường hợp **chưa xác định**.
6. Đánh dấu API nào đã xác minh bằng code, API nào chỉ được nêu trong tài liệu.

**Sản phẩm:**
- `docs/sdk_audit.md`
- `docs/tool_catalog.md`
- `docs/sdk_constraints.md`

**Đánh giá:**

| Tiêu chí | PASS khi | FAIL/BLOCKED khi |
|---|---|---|
| SDK có căn cứ | Chỉ ra được file/đoạn mã hoặc tài liệu nguồn cho mỗi API trọng yếu | API xuất hiện do AI tự đoán |
| Tool catalog | Mỗi tool phát hiện được có tên, chức năng, kiểu đọc/ghi và schema có căn cứ | Thiếu các thuộc tính trọng yếu hoặc không xác minh được nguồn |
| Cách gọi `ToolEnv` | Xác định được chữ ký và vòng đời hợp lệ | Chưa tìm ra API thực hoặc thiếu SDK |
| Quy tắc môi trường | Ghi nhận các ràng buộc truy cập, trace, hash và replay | Không xác định được các ràng buộc quan trọng |

**Điều kiện chuyển P0.2:** Có căn cứ để viết script khởi tạo SDK và thực hiện ít nhất một tương tác an toàn. Nếu thiếu SDK hoặc sample, ghi **BLOCKED**, không tự tạo bản giả để báo PASS.

### P0.2 — Smoke test SDK và môi trường

**Mục tiêu:** Chứng minh có thể chạy SDK thật trong môi trường hợp lệ.

**Công việc giao AI:**
1. Viết script/test nhỏ chỉ để khởi tạo `ToolEnv` theo cách được tài liệu quy định.
2. Thử một thao tác đọc an toàn nếu có tool phù hợp.
3. Lấy `state_hash` thông qua API chính thức nếu được hỗ trợ trong bối cảnh này.
4. In và lưu thông tin test: tên test, command, thời điểm, kết quả, exception và phiên bản môi trường/SDK nếu xác định được.
5. Tách rõ lỗi SDK, lỗi cấu hình, lỗi dữ liệu mẫu và lỗi code test.

**Sản phẩm:**
- `tests/test_sdk_smoke.py`
- `reports/p0_2_smoke.md`

**Đánh giá:**

| Tiêu chí | PASS khi | FAIL/BLOCKED khi |
|---|---|---|
| Khởi tạo | Tạo thành công môi trường theo API thật | Exception hoặc dùng API không có thật |
| Tool đọc | Công cụ trả về phản hồi phù hợp schema trên sample được phép | Lỗi gọi / phản hồi không hợp lệ; BLOCKED nếu không có sample/tool đọc |
| State hash | Nhận được hash trực tiếp từ API hợp lệ (nếu có theo tài liệu) | Tự tính/hash tự chế hoặc chưa chứng minh API tồn tại |
| Tuân thủ | Không đọc file trạng thái bị cấm, không thực hiện ghi ngoài phạm vi | Có hành vi truy cập trái quy tắc |
| Bằng chứng | Có command và log thực thi có thể kiểm tra | Chỉ có code hoặc lời khẳng định “test passed” |

**Điều kiện chuyển P0.3:** Smoke test bắt buộc chạy được, có log thật và không vi phạm quy tắc môi trường. Các phần không được SDK hỗ trợ phải ghi rõ là **N/A** có căn cứ, không tự coi là PASS.

### P0.3 — Kiểm thử tool đọc/ghi và trace

**Mục tiêu:** Xác nhận thao tác thật dẫn đến thay đổi hoặc kết quả như dự kiến; ghi đủ hành động đã gọi.

**Công việc giao AI:**
1. Chọn **một kịch bản đọc** và **một kịch bản ghi đơn giản** trong môi trường phát triển/mẫu được phép.
2. Thiết kế input với tham số hợp lệ từ catalog P0.1.
3. Thực hiện lần lượt qua API chính thức; lưu request, response, thứ tự gọi và lỗi nếu có.
4. Sau thao tác ghi, xác minh qua tool đọc/API hợp lệ khi SDK hỗ trợ; không kiểm tra bằng cách mở trực tiếp state file.
5. Thử thêm chuỗi ít nhất hai lời gọi công cụ có phụ thuộc nếu mẫu phù hợp.

**Sản phẩm:**
- `tests/test_tool_execution.py`
- `reports/p0_3_execution.md`
- `logs/` hoặc cơ chế trace phù hợp quy định và định dạng công cụ.

**Đánh giá:**

| Tiêu chí | PASS khi | FAIL/BLOCKED khi |
|---|---|---|
| Gọi đúng schema | Tên tool và tham số được SDK chấp nhận | Sai tên, kiểu, enum hoặc thiếu trường |
| Read tool | Phản hồi đúng cấu trúc đã xác minh | Kết quả sai hoặc lỗi bất ngờ |
| Write tool | Thao tác được xác minh bằng API hợp lệ | Không thay đổi hoặc thay đổi ngoài dự kiến |
| Trace | Ghi đủ lời gọi thực tế theo thứ tự | Bỏ sót tool call, tự dựng trace không tương ứng thực thi |
| Không bịa dữ liệu | ID và dữ liệu tham chiếu có nguồn hợp lệ từ môi trường | AI sinh ID/đầu vào tưởng tượng |

**Điều kiện chuyển P0.4:** Có tối thiểu một workflow hợp lệ có thể chạy lại, đủ trace và cách xác minh trạng thái sau ghi. Nếu SDK không có tool ghi trong sample, đánh dấu **BLOCKED** và nêu tác động lên P1.

### P0.4 — Replay và đối chiếu `state_hash`

**Mục tiêu:** Kiểm tra tính tái lập của cùng một chuỗi thao tác trên **trạng thái đầu tương đương**.

**Công việc giao AI:**
1. Lưu lại trace thật của workflow P0.3 bằng định dạng phù hợp SDK/định dạng chấm.
2. Tạo môi trường mới từ cùng mẫu/trạng thái ban đầu theo cơ chế chính thức.
3. Replay các lời gọi đúng thứ tự và tham số, sử dụng API replay chính thức nếu có; nếu không, ghi rõ cách thử thay thế được quy định cho phép.
4. Thu thập hash cuối mỗi lần chạy từ API SDK, so sánh và ghi bất kỳ sai khác nào.
5. Kiểm tra không có lời gọi bị lặp, thiếu hoặc đảo thứ tự.

**Sản phẩm:**
- `tests/test_replay.py`
- `reports/p0_4_replay.md`

**Đánh giá:**

| Tiêu chí | PASS khi | FAIL/BLOCKED khi |
|---|---|---|
| Trạng thái đầu | Hai lượt chạy xuất phát từ điều kiện tương đương, có chứng cứ | So sánh hai trạng thái đầu khác nhau |
| Trace fidelity | Replay đúng các lời gọi công cụ thực tế | Bỏ, thêm, đổi thứ tự hoặc sửa tham số |
| Hash tái lập | Hash cuối khớp trong điều kiện SDK xác định là deterministic | Hash khác và chưa xác định nguyên nhân |
| Giải thích sai khác | Có log đủ để khoanh vùng lỗi | Chỉ báo “hash mismatch” mà không có trace |

**Lưu ý:** `state_hash` khớp chỉ chứng minh sự nhất quán của quá trình tái lập trong điều kiện tương đương; **không chứng minh thao tác đã đúng ý người dùng**. Việc đó cần test semantic correctness ở P1.

**Điều kiện chuyển P0.5:** Replay/khả năng tái lập đã được chứng minh hoặc có blocker được mô tả chính xác. Không đánh dấu PASS nếu chưa kiểm chứng được điều kiện trạng thái đầu.

### P0.5 — Negative test và nghiệm thu P0

**Mục tiêu:** Bảo đảm hệ thống xử lý dữ liệu lỗi có kiểm soát trước khi giao quyền chọn tool cho LLM ở P1.

**Công việc giao AI:**
1. Thử tên tool không tồn tại, tham số thiếu/sai kiểu/sai enum và ID không hợp lệ (trên môi trường được phép).
2. Kiểm tra validator/SDK chặn hoặc báo lỗi rõ, không làm tiến trình bị crash không kiểm soát.
3. Xác minh không phát sinh side effect ngoài dự kiến khi lời gọi bị từ chối; chỉ kết luận nếu môi trường cho phép kiểm chứng.
4. Đo thời gian mỗi test, số lời gọi, lỗi và tổng thời gian của workflow thử nghiệm.
5. Tổng hợp kết quả, blocker và quyết định GO/NO-GO sang P1.

**Sản phẩm:**
- `tests/test_negative_cases.py`
- `reports/p0_final_evaluation.md`
- `docs/p1_handover.md`

**Đánh giá:**

| Tiêu chí | PASS khi | FAIL/BLOCKED khi |
|---|---|---|
| Invalid tool | Lỗi được phát hiện và phân loại | Thực thi bất ngờ, crash hoặc phản hồi không rõ |
| Invalid arguments | Dữ liệu sai bị từ chối/kiểm soát phù hợp SDK | Tham số sai đi qua mà không có xử lý hợp lệ |
| Safe failure | Không có side effect trái dự kiến khi từ chối (nếu xác minh được) | Có tác dụng phụ không mong muốn |
| Báo cáo | Có PASS/FAIL/BLOCKED, log và mức độ ảnh hưởng | Thiếu bằng chứng hoặc giấu test thất bại |
| Handover P1 | Có contract rõ cho LLM planner và tool executor | P1 phải đoán lại API hoặc cơ chế trạng thái |

**Điều kiện kết thúc P0:** Các test bắt buộc đều PASS, không còn lỗi nghiêm trọng chưa giải quyết và có đầy đủ bằng chứng. Nếu còn BLOCKED do thiếu điều kiện ngoại cảnh, **không gọi P0 hoàn tất**; mô tả rõ phần P1 nào vẫn có thể phát triển tách biệt.

---

## 4. Bộ test tối thiểu và mẫu đánh giá

**Trạng thái:** `PASS` = có bằng chứng đạt, `FAIL` = thực thi nhưng không đạt, `BLOCKED` = chưa thể thực hiện vì thiếu điều kiện, `N/A` = không áp dụng và có căn cứ từ SDK.

| ID | Giai đoạn | Kiểm thử | Kết quả kỳ vọng | Trạng thái ban đầu |
|---|---|---|---|---|
| T01 | P0.1 | Khảo sát API `ToolEnv` | Có chữ ký/cách khởi tạo có nguồn | NOT RUN |
| T02 | P0.1 | Phân tích catalog và schema | Các tool phát hiện được đều có mô tả có căn cứ | NOT RUN |
| T03 | P0.2 | Khởi tạo môi trường | Khởi tạo thành công | NOT RUN |
| T04 | P0.2 | Gọi một tool đọc | Nhận phản hồi đúng schema | NOT RUN |
| T05 | P0.2 | Lấy `state_hash` | Nhận hash từ API chính thức | NOT RUN |
| T06 | P0.3 | Gọi một tool ghi | Xác minh đúng thay đổi qua API | NOT RUN |
| T07 | P0.3 | Ghi nhận chuỗi lời gọi | Trace khớp thao tác thực tế | NOT RUN |
| T08 | P0.4 | Replay cùng workflow | Hash khớp khi trạng thái đầu tương đương | NOT RUN |
| T09 | P0.5 | Sai tên tool | Phát hiện và kiểm soát lỗi | NOT RUN |
| T10 | P0.5 | Thiếu/sai tham số | Phát hiện và kiểm soát lỗi | NOT RUN |
| T11 | P0.5 | Tham chiếu/ID không hợp lệ | Từ chối hoặc phản hồi đúng thiết kế SDK | NOT RUN |
| T12 | P0.5 | Tổng kết tuân thủ | Không có truy cập cấm, trace đủ, báo cáo đủ | NOT RUN |

### Mẫu ghi kết quả cho từng test

```text
Test ID: T__
Mục tiêu:
SDK / môi trường / sample:
Lệnh đã chạy:
Input (ẩn dữ liệu nhạy cảm nếu có):
Output thực tế:
Kỳ vọng:
Status: PASS | FAIL | BLOCKED | N/A
Thời gian thực thi:
Đường dẫn log hoặc bằng chứng:
Nguyên nhân / hành động khắc phục:
```

---

## 5. Cách chấm mức độ sẵn sàng của P0

**Đề xuất đánh giá nội bộ** (không phải tiêu chí chấm thi):

| Nhóm | Trọng số theo mức độ quan trọng | Câu hỏi đánh giá |
|---|---:|---|
| Hiểu SDK/schema | 20% | Tool và tham số có đúng SDK thật không? |
| Khởi tạo và thao tác công cụ | 25% | Có gọi read/write thật và xác minh được không? |
| Trace + state hash + replay | 30% | Có tái lập trạng thái cuối và ghi đủ lời gọi không? |
| Xử lý lỗi và tuân thủ | 20% | Có chặn dữ liệu sai và tuân thủ giới hạn không? |
| Báo cáo/bàn giao | 5% | Có log và tài liệu để bắt đầu P1 không? |

Chỉ dùng trọng số này để **xếp thứ tự sửa lỗi**, không dùng tổng điểm để bỏ qua lỗi nghiêm trọng. Quy tắc chính là **quality gate**:

- **GO → P1:** Toàn bộ kiểm thử bắt buộc đều PASS; không có lỗi vi phạm quy tắc, lỗi ghi trạng thái, thiếu trace hoặc replay chưa giải thích.
- **CONDITIONAL / BLOCKED:** Một số test chưa thể chạy do thiếu sample/SDK/khả năng reset; chỉ triển khai các phần P1 độc lập và chưa kết luận P0 đạt.
- **NO-GO:** Sai API/schema, thao tác gây state không mong muốn, log thiếu, hash giả, replay sai hoặc vi phạm quy tắc truy cập môi trường.

> Độ trễ của P0 chỉ là tín hiệu về chi phí SDK. Giới hạn **30 giây/mẫu** là yêu cầu đầu-cuối của hệ thống LifeMate, nên phải benchmark lại sau khi có LLM và ASR; không thể chứng minh tuân thủ chỉ từ test P0.

### Bảng đánh giá tổng hợp (điền sau khi AI chạy test)

| Giai đoạn | Trạng thái | Bằng chứng | Blocker | Quyết định |
|---|---|---|---|---|
| P0.1 | NOT RUN | — | Chưa đánh giá | Chưa mở P0.2 |
| P0.2 | NOT RUN | — | Chưa đánh giá | Chưa mở P0.3 |
| P0.3 | NOT RUN | — | Chưa đánh giá | Chưa mở P0.4 |
| P0.4 | NOT RUN | — | Chưa đánh giá | Chưa mở P0.5 |
| P0.5 | NOT RUN | — | Chưa đánh giá | Chưa nghiệm thu P0 |

---

## 6. Quy trình làm việc với AI Coding Agent

Với mỗi giai đoạn, sử dụng chu kỳ **giao phạm vi → AI code → AI chạy test → đọc bằng chứng → quyết định bước tiếp theo**.

1. Giao **duy nhất một giai đoạn** (ví dụ P0.1 và P0.2 là lượt đầu, không cho tự viết P1).
2. Yêu cầu AI chỉ sử dụng API thật từ workspace; phần thiếu phải báo **BLOCKED**.
3. Yêu cầu AI chạy command cụ thể, lưu output, status và exception.
4. Tự kiểm tra ba điều: **test đã thực sự chạy chưa**, **có can thiệp/đọc file bị cấm không**, **bằng chứng có chứng minh kết luận không**.
5. Chỉ cho AI tiếp tục khi điều kiện chuyển bước đã đạt; nếu không, yêu cầu sửa đúng lỗi đang có.

### Prompt khung dùng cho từng giai đoạn

```markdown
# ROLE
Bạn là Senior Python Engineer chuyên SDK Integration, AI Agent Tool Calling và Automated Testing.

# CONTEXT
Dự án LifeMate sử dụng `zaic_tools`. Hãy đọc tài liệu cuộc thi, SDK và code hiện có trong workspace trước khi triển khai.

# TASK
Chỉ triển khai: [P0.X — tên giai đoạn].

# REQUIRED OUTPUT
1. Code thực tế và file test.
2. Command đã thực sự chạy.
3. Kết quả PASS / FAIL / BLOCKED / N/A của từng test.
4. Log, output và bằng chứng.
5. Nguyên nhân lỗi, rủi ro còn tồn tại.
6. Đề xuất GO / NO-GO cho giai đoạn tiếp theo.

# RULES
- Không invent API, tool, ID, schema hoặc output.
- Không đọc trực tiếp state.json hoặc <split>_environment/.
- Chỉ dùng API và dữ liệu được phép theo SDK/quy định cuộc thi.
- Không viết tiếp giai đoạn sau nếu chưa được yêu cầu.
- Không tuyên bố test PASS khi chưa thực sự chạy.
- Nếu thiếu điều kiện, ghi BLOCKED kèm hướng khắc phục.

# STOP
Dừng ngay sau khi hoàn thành báo cáo của giai đoạn hiện tại.
```

---

## 7. Kết luận và bước đầu tiên

**Bắt đầu bằng P0.1 → P0.2**, không khởi đầu bằng fine-tuning, ASR hay framework Agent phức tạp. Hai đầu ra đầu tiên cần có là **catalog/schema có căn cứ** và **smoke test SDK chạy thật**.

**Tiêu chí nghiệm thu quan trọng nhất của toàn P0:** Các lời gọi công cụ thực sự hợp lệ, được ghi đầy đủ, tạo ra trạng thái có thể kiểm chứng và có thể tái lập bằng replay trong điều kiện tương đương, mà không vi phạm cơ chế truy cập môi trường. Sau đó mới bắt đầu P1 **Text-to-Tool**, nơi LLM tự chọn tool từ yêu cầu tiếng Việt.
