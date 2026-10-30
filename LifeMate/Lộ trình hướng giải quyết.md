# LifeMate — Hướng giải quyết, kiến trúc và đánh giá tính khả thi

> **Phạm vi:** Nội dung từ **phần 4 đến phần 9** của bản phân tích bài toán LifeMate — Vietnamese Voice-to-Action AI Agent.  
> **Tài liệu gốc:** `LifeMate_Competition_Guide(1).md`.  
> **Lưu ý:** Các mức ưu tiên, kiến trúc, lựa chọn mô hình và nhận định khả thi bên dưới là **đề xuất kỹ thuật**, không phải quy định hoặc kết quả thực nghiệm do ban tổ chức công bố.

---

## 4. Nên tập trung giải quyết vấn đề nào trước?

Đề xuất thứ tự ưu tiên triển khai:

| Mức ưu tiên | Hạng mục | Mục tiêu | Mức độ ưu tiên |
|---|---|---|---|
| **P0** | **Hiểu và kiểm soát `zaic_tools`** | Tìm hiểu JSON schema, các tool đọc/ghi, cách tạo `state_hash`, cơ chế replay và giới hạn môi trường. | Rất cao |
| **P1** | **Agent lập kế hoạch và thực thi** | Gọi đúng chuỗi hành động, đúng tham số, đúng trạng thái cuối trên đầu vào **văn bản chuẩn**. | Rất cao |
| **P2** | **Xử lý ngữ cảnh và tham số tiếng Việt** | Chuẩn hóa thời gian, số tiền, địa chỉ, thiết bị, tham chiếu ngữ cảnh và lịch sử hội thoại. | Cao |
| **P3** | **Kết nối và tối ưu ASR** | Đo lỗi nhận dạng giọng địa phương và những sai lệch ảnh hưởng đến thao tác. | Trung bình–cao |
| **P4** | **Fine-tuning và tối ưu tốc độ** | Chỉ tiến hành khi số liệu cho thấy mô hình nền là nút thắt hiệu năng/độ chính xác. | Sau cùng |

### Vì sao nên làm P0 và P1 trước ASR?

Nếu Agent được cung cấp **văn bản chính xác hoàn toàn** mà vẫn không gọi đúng công cụ hoặc tạo ra trạng thái cuối sai, cải thiện nhận dạng giọng nói sẽ chưa giải quyết được vấn đề chính.

Ngược lại, khi hệ thống chạy tốt với văn bản, việc đưa ASR vào trở thành một bài toán độc lập, dễ kiểm thử và tối ưu hơn. Nên triển khai theo thứ tự:

1. Xác thực `zaic_tools`, schema và quy trình tính trạng thái.
2. Xây dựng **Text-to-Tool baseline** trước.
3. Bổ sung lập kế hoạch nhiều bước và xử lý ngữ cảnh.
4. Kết nối ASR để chuyển thành **Voice-to-Tool**.
5. Tối ưu bằng dữ liệu lỗi thực nghiệm, thay vì fine-tune ngay từ đầu.

**Ưu tiên chính:** Tối đa hóa xác suất **thực thi đúng hành động và trạng thái cuối**, không chỉ hiểu đúng câu nói.

---

## 5. Kiến trúc khuyên sử dụng

Đề xuất kiến trúc **Hybrid AI Agent**: phối hợp ASR, LLM lập kế hoạch, các quy tắc kiểm tra tham số và một bộ thực thi công cụ có kiểm soát.

```mermaid
flowchart TD
    A["Vietnamese Audio<br/>Yêu cầu giọng nói"] --> B["ASR Model<br/>Speech-to-Text"]
    B --> C["Vietnamese Normalizer<br/>Ngày giờ, số tiền, đơn vị, tên gọi"]
    C --> D["LLM Agent Planner<br/>Intent, ngữ cảnh, lựa chọn công cụ"]
    D --> E["Schema Validator + Policy Engine<br/>Kiểm tra tool, tham số, tính hợp lệ"]
    E --> F["Tool Executor — zaic_tools<br/>Thực thi và đọc kết quả"]
    F --> G{"Đã hoàn thành yêu cầu?"}
    G -- "Chưa" --> D
    G -- "Đã hoàn thành" --> H["Submission Builder<br/>tool_calls + env.get_state_hash()"]
```

### 5.1. Vai trò của từng thành phần

| Thành phần | Chức năng |
|---|---|
| **ASR** | Chuyển âm thanh tiếng Việt thành văn bản. |
| **Vietnamese Normalizer** | Chuẩn hóa thông tin có thể suy ra chắc chắn như ngày giờ, số tiền, đơn vị; tránh làm mất thông tin quan trọng. |
| **LLM Agent Planner** | Hiểu yêu cầu, đọc ngữ cảnh và phản hồi từ tool, chọn hành động và tham số tiếp theo. |
| **Schema Validator** | Kiểm tra tên tool, kiểu dữ liệu, tham số bắt buộc, giá trị cho phép. |
| **Policy Engine** | Kiểm soát trường hợp thiếu thông tin, ngoài phạm vi, hoặc hành động không phù hợp với điều kiện hiện tại. |
| **Tool Executor** | Thực thi đúng lời gọi qua `zaic_tools`, ghi lại toàn bộ lời gọi, trả kết quả về Agent. |
| **Submission Builder** | Xuất các lời gọi thực tế và `state_hash` do môi trường sinh ra. |

**Nguyên tắc quan trọng:** LLM có thể quyết định bước tiếp theo nhưng không nên được giao độc quyền các thao tác có quy tắc xác định, như kiểm tra JSON schema, đối chiếu ID hợp lệ, chuyển đổi kiểu dữ liệu và tính toán thời gian.

Agent có thể cần lập kế hoạch **nhiều lượt**: công cụ đọc dữ liệu ở bước trước cung cấp thông tin để chọn công cụ và tham số ở bước sau.

### 5.2. Gợi ý lựa chọn mô hình ban đầu

| Thành phần | Ứng viên | Quy mô tham số gần đúng |
|---|---|---:|
| ASR | [PhoWhisper-small](https://huggingface.co/vinai/PhoWhisper-small) | ~244 triệu |
| LLM | [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | ~4 tỷ |
| Chuẩn hóa / kiểm tra tham số | Python + quy tắc | Không cần mô hình lớn |
| Thực thi | `zaic_tools` | SDK cuộc thi |

Với cặp ASR và LLM trên, tổng số tham số mô hình ước tính **~4,24B**, nằm dưới giới hạn **6B** toàn hệ thống và **5B** riêng LLM.

Nếu ASR-small có tỷ lệ lỗi cao trên dữ liệu giọng vùng miền, có thể benchmark **PhoWhisper-medium** (~769M tham số). Khi đó tổng ASR + LLM khoảng **4,77B**, vẫn dưới giới hạn tham số. Tuy nhiên cần đo tốc độ và bộ nhớ thực tế trước khi lựa chọn.

Có thể nghiên cứu [faster-whisper](https://github.com/SYSTRAN/faster-whisper) để tối ưu ASR bằng CTranslate2, với điều kiện checkpoint và quy trình chuyển đổi tương thích.

**Không nên mặc định mô hình lớn hơn sẽ tốt hơn:** cần so sánh độ chính xác theo tác vụ, mức dùng bộ nhớ và thời gian đầu-cuối của toàn pipeline.

---

## 6. Tính khả thi theo các giới hạn cuộc thi

Theo tài liệu LifeMate, các giới hạn quan trọng gồm:

- Tổng tham số toàn hệ thống (ASR, LLM và thành phần khác): **dưới 6B**.
- LLM: **dưới 5B tham số**.
- Context tối đa của LLM: **16.384 token**.
- Thời gian tối đa: **30 giây/mẫu**; lỗi hoặc timeout được chấm 0.
- Chạy suy luận **hoàn toàn offline**, không sử dụng dịch vụ hoặc API mạng.
- Phần cứng chấm: **1 × NVIDIA A30**, **16-core Intel Xeon Gold 6442Y**, **64 GB RAM**.
- Cần giải mã có tính **deterministic**, cố định seed và bảo đảm khả năng tái lập.

### 6.1. Bảng đánh giá tính khả thi

| Điều kiện | Đánh giá | Giải thích |
|---|---|---|
| Tổng tham số dưới 6B | **Khả thi cao** | Kiến trúc đề xuất dùng ASR + LLM khoảng 4,24B. |
| LLM dưới 5B | **Khả thi cao** | Ứng viên LLM có quy mô khoảng 4B. |
| Context tối đa 16K | **Khả thi có điều kiện** | Cần chọn lọc tool schema, lịch sử và kết quả công cụ liên quan. |
| Chạy offline | **Khả thi cao** | Đóng gói sẵn trọng số, tokenizer, runtime, thư viện và tài nguyên. |
| 30 giây/mẫu | **Cần benchmark** | Phụ thuộc độ dài audio, số bước Agent, ASR, LLM và chi phí thực thi. |
| GPU NVIDIA A30 | **Có triển vọng** | Phải đo sử dụng VRAM, KV cache, runtime và mức cạnh tranh tài nguyên giữa ASR/LLM. |
| State hash chính xác | **Rủi ro cao** | Sai hoặc thiếu thao tác có thể khiến trạng thái cuối không trùng với gold. |
| Private test chưa biết trước | **Rủi ro cao** | Đòi hỏi tổng quát hóa trên cách diễn đạt, ngữ cảnh và chuỗi tác vụ mới. |

Không thể khẳng định đạt giới hạn 30 giây chỉ dựa trên số tham số. Cần chạy benchmark đầu-cuối trong môi trường gần với Docker chấm thi.

### 6.2. Các điểm dễ khiến giải pháp thất bại

**1. Hiểu đúng nhưng trạng thái cuối sai**

Một thao tác bị bỏ sót (ví dụ chỉ tắt 3/4 thiết bị) có thể làm `state_hash` không khớp; với mẫu có lời gọi công cụ, điểm mẫu có thể bằng 0.

**2. LLM bịa tham số hoặc gọi công cụ không tồn tại**

Cần giới hạn tên công cụ và tham số theo schema thực tế; chỉ thực thi lời gọi đã kiểm tra.

**3. ASR nhận sai chi tiết quan trọng**

Ví dụ nhầm 15 giờ thành 5 giờ, hoặc nhầm số tiền và tên người nhận, có thể khiến thao tác hoàn toàn sai dù câu nói được chép lại khá sát.

**4. Vi phạm quy trình truy cập môi trường**

Quy định không cho đọc `state.json` hoặc nội dung trong `<split>_environment/` trực tiếp. Phải dùng **đúng một `ToolEnv` trên mỗi mẫu**, truy cập dữ liệu thông qua `zaic_tools`, và đưa **mọi lời gọi thực tế** vào submission.

**5. Dùng dữ liệu không được phép để tinh chỉnh**

Ban tổ chức cấm gán nhãn `public_test`/`private_test` (bằng người hoặc mô hình/dịch vụ bên ngoài) để huấn luyện hoặc tinh chỉnh giải pháp. Nên sử dụng dữ liệu công khai hợp lệ và dữ liệu tổng hợp được phép tạo trong giai đoạn phát triển.

**6. Không tái lập kết quả khi replay**

Cần kiểm soát random seed, decoding, trình tự gọi công cụ và quá trình xuất `state_hash` để kết quả trong Docker tương thích với kết quả submitted.

---

## 7. Lộ trình triển khai thực tế

Không nên bắt đầu bằng fine-tuning hoặc thu thập dữ liệu âm thanh lớn. Nên chia thành bốn giai đoạn có thể kiểm thử độc lập:

| Giai đoạn | Công việc | Đầu ra mong muốn |
|---|---|---|
| **1. Text-to-Tool baseline** | Đưa câu tiếng Việt dạng text vào Agent, tích hợp `zaic_tools`. | Thực thi đúng các tác vụ cơ bản, có log và state hash. |
| **2. Multi-step Agent** | Thêm đọc dữ liệu, lịch sử, ngữ cảnh, phụ thuộc giữa các bước và xử lý thiếu thông tin. | Thực hiện đúng các tác vụ phức tạp. |
| **3. Voice-to-Tool** | Tích hợp ASR, chuẩn hóa số tiền, thời gian, địa chỉ và tên gọi. | Chạy được từ audio tiếng Việt đầu vào. |
| **4. Evaluation & Optimization** | Đo lỗi, replay, độ trễ, tài nguyên, tính ổn định và Docker offline. | Pipeline có thể tái lập và đáp ứng yêu cầu cuộc thi. |

Ở giai đoạn 1, **không chỉ viết cứng vài câu lệnh**. Agent cần đọc và sử dụng schema của các công cụ được cấp, chọn ứng dụng phù hợp và kiểm tra tham số. Có thể thử trước trên smart home, reminders, email, sau đó mở rộng sang banking, ride-hailing và food delivery, tùy vào bộ công cụ thực sự có trong môi trường.

### 7.1. Đo chất lượng như thế nào?

Không nên chỉ nhìn vào độ chính xác nhận dạng giọng nói hoặc phân loại intent. Cần có bộ kiểm thử riêng, độc lập với tập test không được phép gán nhãn để tinh chỉnh.

| Chỉ số | Mục đích |
|---|---|
| **ASR WER/CER** | Đo lỗi nhận dạng tiếng nói. |
| **Intent accuracy** | Đo hiểu đúng loại yêu cầu. |
| **Slot/argument exact match** | Đo độ chính xác tham số. |
| **Tool selection accuracy** | Đo chọn đúng công cụ. |
| **End-to-end state success** | Đo tỷ lệ đạt trạng thái cuối mong muốn. |
| **Tool-call F1** | Đo mức độ khớp các lời gọi công cụ. |
| **P95 latency** | Kiểm soát độ trễ ở gần mức xấu nhất. |
| **Timeout/error rate** | Đo độ ổn định khi chạy offline. |

**Chỉ số ưu tiên:** `end-to-end state success`, vì điều kiện khớp `state_hash` ảnh hưởng trực tiếp tới điểm mẫu.

### 7.2. Cách tìm nguyên nhân lỗi

Tách kết quả theo các cấp:

1. **Text-to-Tool oracle:** nhập bản chép lời chuẩn để kiểm tra riêng Agent và công cụ.
2. **Voice-to-Tool:** nhập âm thanh để đo phần lỗi mới sinh ra từ ASR.
3. **Tool replay:** phát lại các lời gọi trong môi trường đúng quy định để xác thực trạng thái.
4. **Latency profiling:** tách chi phí ASR, lập kế hoạch, số lượt LLM, gọi công cụ và xuất submission.

Việc tách các cấp này giúp tránh tinh chỉnh ASR để chữa lỗi thực ra phát sinh ở Planner, hoặc tăng kích thước LLM để chữa lỗi schema.

---

## 8. So sánh các hướng giải quyết

| Phương pháp | Ưu điểm | Nhược điểm | Đánh giá |
|---|---|---|---|
| **Rule-based hoàn toàn** | Nhanh, dễ kiểm soát, dễ tái lập. | Khó bao phủ tiếng Việt tự nhiên và tác vụ nhiều bước. | Thích hợp làm baseline. |
| **LLM Agent thuần túy** | Linh hoạt, tạo nguyên mẫu nhanh. | Dễ sai tool/schema và khó kiểm soát trạng thái. | Không ưu tiên là kiến trúc cuối. |
| **Hybrid LLM + Rules + Tool Executor** | Cân bằng khả năng hiểu ngôn ngữ với tính đúng đắn khi thực thi. | Cần thiết kế orchestration và luồng phản hồi công cụ. | **Khuyên dùng.** |
| **Fine-tune LLM ngay từ đầu** | Có tiềm năng chuyên biệt hóa theo tác vụ. | Cần dữ liệu tốt, tốn nguồn lực, khó xác định nguyên nhân lỗi trước khi có baseline. | Chưa nên triển khai ngay. |

### Tại sao ưu tiên Hybrid Agent?

Vì điểm số không chỉ phụ thuộc vào khả năng hiểu ý định, mà còn phụ thuộc vào việc:

- Chọn đúng công cụ có sẵn.
- Truyền đúng tham số có cấu trúc.
- Thực thi đầy đủ thao tác theo kết quả của các bước trước.
- Biết khi nào phải hỏi thêm hoặc trả về `[]`.
- Tạo được trạng thái cuối đúng và có thể tái lập.

Những khâu có quy tắc xác định nên được bảo đảm bằng code; LLM tập trung vào xử lý ngôn ngữ, ngữ cảnh và lập kế hoạch.

---

## 9. Kết luận về tính khả thi

| Mục tiêu | Đánh giá |
|---|---|
| Xây dựng nguyên mẫu hoàn chỉnh | **Khả thi cao** |
| Tuân thủ giới hạn tham số và chạy offline | **Khả thi cao**, với thiết kế phù hợp |
| Thực hiện chính xác yêu cầu nhiều tác vụ | **Khả thi có điều kiện**, cần kiểm thử thực tế |
| Đạt điểm cao trên private test | **Chưa thể xác định** |

Tài liệu hiện tại chưa cho biết đầy đủ phân bố loại tác vụ, độ dài âm thanh, số lượng công cụ thực tế, dữ liệu mẫu hoặc kết quả benchmark baseline. Vì vậy **chưa đủ cơ sở để dự đoán điểm số cụ thể hay thứ hạng**.

### 9.1. Hướng nên chọn

**Tập trung xây dựng Agent có khả năng thực thi chính xác, thay vì cố huấn luyện một ASR hoặc LLM hoàn toàn mới.**

Ba trọng tâm chính:

1. **Tool orchestration:** Lập kế hoạch, gọi đúng công cụ, xử lý phụ thuộc giữa các hành động.
2. **State correctness:** Đảm bảo mọi thao tác tạo ra trạng thái cuối đúng, kết quả replay và `state_hash` chính xác.
3. **Vietnamese semantic grounding:** Chuyển ngôn ngữ tự nhiên thành các tham số cụ thể, bám sát ngữ cảnh người dùng và dữ liệu từ ứng dụng.

### 9.2. Định hướng nghiên cứu kỹ thuật

**Reliable Vietnamese Voice-to-Action Agent: Context-Aware Tool Planning and State-Consistent Execution**

Tức là nghiên cứu cách kết hợp LLM nhỏ với kiểm tra schema, quy tắc và lập kế hoạch nhằm cải thiện độ chính xác thực thi, đặc biệt trong các yêu cầu tiếng Việt nhiều bước.

### 9.3. Việc nên làm ngay

1. Đọc SDK, danh sách tool/schema thực tế và một số sample hợp lệ của `zaic_tools`.
2. Tạo baseline **Text-to-Tool** sử dụng trực tiếp input dạng văn bản.
3. Đo trạng thái cuối, lỗi gọi công cụ và thời gian thực thi.
4. Chỉ sau khi Agent xử lý tốt input văn bản mới tích hợp ASR.
5. Tiến hành tối ưu/fine-tune theo **những loại lỗi đã đo**, thay vì phỏng đoán.

**Kết luận ngắn:** Thành công của LifeMate phụ thuộc nhiều nhất vào độ tin cậy **từ yêu cầu → công cụ → trạng thái cuối**, không phải độ tự nhiên của câu trả lời bằng giọng nói.

---

## Tài liệu tham khảo

- Tài liệu cuộc thi do người dùng cung cấp: `LifeMate_Competition_Guide(1).md`, đặc biệt mục **1.1–1.3, 2 và 3**.
- [PhoWhisper-small — VinAI / Hugging Face](https://huggingface.co/vinai/PhoWhisper-small).
- [Qwen3-4B-Instruct-2507 — Hugging Face](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507).
- [faster-whisper — GitHub](https://github.com/SYSTRAN/faster-whisper).

> Các lựa chọn mô hình là ứng viên để benchmark. Khi triển khai thực tế, cần xác minh license, thời điểm công bố và tính phù hợp với quy định của cuộc thi.
