# LifeMate — Architecture Overview

## 1. Giới thiệu tổng quan
LifeMate là trợ lý ảo hỗ trợ người dùng tương tác thông minh qua giọng nói và công cụ đa dạng (Smart Home, Calendar, Weather, Email, v.v.).

Dự án được phân rã thành các giai đoạn mô-đun hóa độc lập (Phased Modular Architecture) nhằm tối ưu cho quá trình AI-assisted Development:
- Tránh AI đọc tài nguyên dư thừa.
- Ngăn ngừa sửa nhầm code nền tảng đã chạy ổn định.
- Tái sử dụng linh kiện tối đa qua tầng `shared/`.

---

## 2. Cấu trúc thư mục cấp cao

```text
LifeMate/
├── AGENTS.md                  # Quy chuẩn và kỷ luật bắt buộc cho AI Agents
├── Guide_to_chuc_file.md      # Hướng dẫn tổ chức file & nhiệm vụ
├── Lộ trình hướng giải quyết.md # Lộ trình kỹ thuật tổng thể P0 -> P3
├── Data/                      # Dữ liệu train, public_test và zaic_tools gốc (root)
├── docs/                      # Tài liệu kiến trúc, bàn giao và contract giao tiếp
│   ├── ARCHITECTURE.md        # Bản đặc tả kiến trúc tổng thể (file này)
│   ├── P0_HANDOFF.md          # Tài liệu bàn giao hoàn chỉnh P0
│   └── TOOL_GATEWAY_CONTRACT.md # Chuẩn giao tiếp Gateway giữa Agent và Tools
├── P0/                        # Giai đoạn P0: Kiểm soát & Đánh giá zaic_tools SDK
│   ├── docs/                  # Báo cáo kỹ thuật chi tiết của P0
│   ├── scripts/               # Script tạo catalog và công cụ phân tích
│   └── tests/                 # Bộ 21 bài test hồi quy cho SDK và ToolEnv
├── P1/                        # Giai đoạn P1: Text-to-Tool Agent
│   └── README.md              # Mục tiêu, phạm vi và kế hoạch P1.1
├── P2/                        # Giai đoạn P2: Vietnamese Context Processing
├── P3/                        # Giai đoạn P3: ASR (Audio to Text)
├── shared/                    # Module dùng chung (configs, gateway interfaces)
│   ├── __init__.py
│   ├── env_config.py          # Cấu hình path và dynamic setup zaic_tools
│   └── tool_gateway.py        # Interface định nghĩa ToolGatewayProtocol
└── integration/               # Pipeline tích hợp toàn diện E2E
```

---

## 3. Luồng dữ liệu giữa các module (Data & Control Flow)

```mermaid
flowchart LR
    Audio["Audio Input (User)"] --> P3["P3: ASR Speech-to-Text"]
    P3 --> P2["P2: Vietnamese Context Resolver"]
    P2 --> P1["P1: Text-to-Tool Agent (LLM)"]
    P1 --> Gateway["shared: Tool Gateway Protocol"]
    Gateway --> P0["P0: ToolEnv (zaic_tools SDK)"]
    P0 --> Result["State Changes & Observation"]
    Result -.-> P1
```

1. **P3 (ASR):** Tiếp nhận file âm thanh và chuyển đổi thành văn bản tiếng Việt.
2. **P2 (Vietnamese Context):** Xử lý đặc thù tiếng Việt, chuẩn hóa ngày tháng, tên người, ngữ cảnh hội thoại.
3. **P1 (Text-to-Tool):** Tiếp nhận prompt và catalog công cụ để sinh ra chuỗi function call tương ứng.
4. **shared (Gateway):** Cung cấp ranh giới cách ly (sandbox/protocol). P1 chỉ gọi hàm qua Gateway, không thao tác trực tiếp với file hệ thống.
5. **P0 (Environment Execution):** Đảm nhiệm việc thực thi tool thực tế, cập nhật mock environment an toàn và trích xuất `state_hash`.
6. **integration:** Nơi ghép nối toàn bộ pipeline từ P3 -> P2 -> P1 -> P0 và đánh giá trên tập test.

