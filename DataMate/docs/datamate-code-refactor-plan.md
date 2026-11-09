# Kế Hoạch Refactor Toàn Diện Mã Nguồn DataMate

Tài liệu này đề xuất phương án tái cấu trúc mã nguồn (code refactor) chuyên sâu cho workspace `DataMate`, giải quyết triệt để 2 vấn đề lớn:
1. **Tuân thủ tuyệt đối Rule 4 (No Human in the Loop)**: Loại bỏ hoàn toàn mọi logic cắm cứng theo `business_id` (như `if business_id == "dev_012":`) hay `question_id`, chuyển 100% sang **Thuật toán hướng dữ liệu tổng quát** để thích ứng hoàn hảo với dữ liệu mới ở Round 2 (Private Test).
2. **Chuẩn hóa kiến trúc Modular, OOP & SOLID**: Chia nhỏ các file quá dài (`query_tools.py` 1,535 dòng, `profiler.py` 473 dòng, `tool_agent.py` 411 dòng), tách riêng `interfaces.py`, `constants.py`, `helpers/utils`, bổ sung tài liệu công cụ và kiến trúc toàn trình.

---

## 1. Phân Tích Pháp Lý Cuộc Thi: Rule 4 vs. Rule 5 (Competition Rules Compliance)

Đối chiếu trực tiếp với quy chế chính thức tại [docs/competition_info/rules.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/docs/competition_info/rules.md):

### 1.1. Điểm Hợp Lệ 100% (Được ban tổ chức khuyến khích)
Theo **Rule 5 (Code Execution)**:
> *"Your agent may generate and execute code inside the container; this is expected but not required."*

- Việc xây dựng sẵn các **Domain Query Tools** (`revenue_clean`, `sales_quantity`, `compare_periods`, `unique_count`, `table_filter`...) trong [src/modules/tools/](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/src/modules/tools/) là **hoàn toàn đúng luật**.
- Đây là mô hình chuẩn của **AI Agent sử dụng công cụ (Tool-use / Function-calling)**: SLM đóng vai trò người lập kế hoạch (Planner) và gọi các công cụ thực thi trên CSDL DuckDB/Pandas một cách tất định (deterministic).

---

### 1.2. Điểm BỊ CẤM TUYỆT ĐỐI (Rule 4 — Cực kỳ nguy hiểm!)
Theo **Rule 4 (No Human in the Loop)** dòng 37:
> ⚠️ **"Hard-coding answers, or logic keyed on question or business identifiers, is strictly prohibited."**  
> *(Nghiêm cấm tuyệt đối việc hard-code đáp án, hoặc viết logic rẽ nhánh dựa trên ID câu hỏi hoặc ID của business).*

Hàm ý sống còn cho giải đấu:
1. **Không được viết logic cắm cứng theo `question_id`:**  
   Ví dụ: `if question_id == "q_027f5441831d": ...` $\rightarrow$ **Phạm luật ngay lập tức**.
2. **Không được viết logic cắm cứng theo `business_id`:**  
   Trong code hiện tại ([src/data/profiler.py:292](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/src/data/profiler.py#L292)) đang tồn tại dòng:
   ```python
   # ❌ ĐANG PHẠM LUẬT RULE 4 TRONG CODE HIỆN TẠI:
   if business_id == "dev_012":
       canonical_map = ...
   ```
   - **Hậu quả 1 (Disqualified):** Ban tổ chức sẽ kiểm tra mã nguồn khi chấm Docker ở Round 2. Nếu phát hiện code rẽ nhánh theo `business_id` (`dev_001`, `dev_012`...) thì đội thi sẽ bị **hủy tư cách (disqualified)**.
   - **Hậu quả 2 (Private Test Fail):** Ở **Round 2 (Private Test)**, dữ liệu gồm các business hoàn toàn mới (ví dụ `test_001`, `test_015`... hoặc tên ngẫu nhiên). Mọi logic viết riêng cho chữ `dev_012` sẽ **không chạy được**, điểm số sẽ về âm!

---

### 1.3. Giải Pháp: Chuyển Sang "Thuật Toán Hướng Dữ Liệu Tổng Quát" (Data-Driven Generalized Algorithms)

Thay vì rẽ nhánh theo `business_id`, toàn bộ logic tiền xử lý và công cụ được chuyển sang thuật toán suy diễn động dựa trên **cấu trúc cột thực tế** và **nội dung file `README.md`**:

| Nghiệp vụ dữ liệu | Cách viết CŨ (Phạm luật Rule 4) | Thuật toán MỚI (100% hợp lệ & chạy tốt Private Test) |
| :--- | :--- | :--- |
| **Gộp các sheet tháng** | Cắm cứng danh sách tên sheet của `dev_002`, `dev_012` | **Tự động nhận diện cấu trúc:** Quét các sheet trong file Excel; nếu các sheet có cùng cấu trúc cột và tên sheet khớp regex thời gian (`T\d+`, `Thang_\d+`, `\d{1,2}[-_/]\d{2,4}`) $\rightarrow$ tự động forward-fill cấp đơn và gộp bảng. |
| **Quy đổi đơn vị từ README** | Cắm cứng các hệ số quy đổi của `dev_001` hay `dev_010` | **Parser README tự động (`ReadmeUnitParser`):** Đọc file `README.md` của bất kỳ business nào, dùng regex/NLP quét các mẫu `1 <đơn vị lớn> = <N> <đơn vị nhỏ>` (hoặc `1 <thùng/hộp/lốc> = <N> <lon/gói/chai>`) để tự động sinh bảng tra cứu quy đổi. |
| **Chuẩn hóa biệt danh (Aliases)** | Cắm cứng map 12 tên thợ cho riêng `dev_012` | **Thuật toán so khớp mờ danh mục chéo (`CrossTableAliasMatcher`):** Nếu trong thư mục có bảng nhân sự/thợ/khách có cột `Họ tên`, và bảng nghiệp vụ có cột `Thợ`/`Nhân viên` chứa các từ cuối của họ tên đó $\rightarrow$ tự động map về họ tên đầy đủ mà không cần quan tâm là business nào. |
| **Tách Topping & Size** | Cắm cứng cho riêng `dev_002` | **Nhận diện mẫu toàn cục:** Quét cột tên mặt hàng; nếu phát hiện pattern `\((M|L)\)` thì trích xuất Size; nếu phát hiện `\+\s*\d*\s*[\w\s]+\(\d+\)` thì tự động tách dòng Topping theo Rulebook §6. |
| **Loại bỏ Khách lẻ khi xếp hạng** | Viết riêng cho câu hỏi `dev_001`, `dev_005` | **Quy tắc chung toàn hệ thống:** Mọi truy vấn xếp hạng khách hàng trong tool đều tự động filter bỏ các dòng `Khách hàng IN ('khách lẻ', 'lẻ', 'kl', 'khách vãng lai')` theo Rulebook §3. |

> [!CAUTION]
> **Quy Tắc Vàng:** Tuyệt đối không dùng bất kỳ biến `business_id == "..."` hay `question_id == "..."` nào trong toàn bộ thư mục `src/`. Mọi logic phải được suy ra tự động từ chính file dữ liệu và file `README.md` của business đó.

---

## 2. Kiến Trúc Modular Đích (Target Architecture)

```mermaid
flowchart TD
    subgraph Core["src/core/ (Core Contracts & Constants)"]
        I["interfaces.py<br/>(ToolPlan, ToolResult, Decision, BaseTool, BaseLLMProvider)"]
        C["constants.py<br/>(METRICS, FILTER_OPS, RELATIVE_PERIODS, BANNER_PREFIXES)"]
        E["exceptions.py<br/>(ToolPlanError, DataMateError)"]
    end

    subgraph Common["src/common/ (Shared Utilities & Data-driven Algorithms)"]
        U1["text_utils.py<br/>(unicode NFC/NFD, fold_text, normalize_ws, clean_col_name)"]
        U2["dataframe_utils.py<br/>(strip_subtotals, ffill_group, require_column, drop_duplicates)"]
        U3["type_helpers.py<br/>(to_datetime, to_money, to_qty, round_half_up)"]
        U4["readme_parser.py<br/>(Thuật toán trích xuất bảng quy đổi từ README.md)"]
        U5["alias_matcher.py<br/>(Thuật toán so khớp mờ danh mục chéo tự động)"]
    end

    subgraph Modules["src/modules/ (Domain & Execution Modules)"]
        subgraph ToolsPkg["modules/tools/ (Strategy & Registry Pattern)"]
            TB["base.py (BaseTool ABC)"]
            TR["registry.py (ToolRegistry & execute_tool dispatcher)"]
            QE["query_engine.py (Tabular query builder, filters, join, shift)"]
            T1["catalog_tool.py"]
            T2["aggregate_tool.py"]
            T3["compare_tool.py & ratio_tool.py"]
            T4["values_tool.py & lookup_tool.py"]
            T5["rank_tool.py & debt_flow_tool.py"]
            T6["resolve_entity_tool.py & revenue_clean_tool.py"]
            T7["convert_units_tool.py, balance_tool.py, resolve_period_tool.py"]
        end

        subgraph AgentsPkg["modules/agents/"]
            AB["base_agent.py"]
            TA["tool_agent.py (ReAct Tool Loop)"]
            AP["prompts/ (tool_guide.py, schemas.py)"]
        end

        subgraph ProfilerPkg["modules/profiler/"]
            PL1["excel_loader.py (Auto-header & subtotal cleanup)"]
            PL2["csv_loader.py (Auto-encoding & delimiter)"]
            PL3["schema_summarizer.py (Digest & compact metadata)"]
            PL4["compiler.py (Business bundle compiler)"]
        end

        subgraph ProvidersPkg["modules/providers/"]
            PB["base.py (BaseLLMProvider)"]
            PG["groq_provider.py"]
            PV["vllm_provider.py"]
            PW["chatgpt_web_provider.py"]
        end
    end

    Core --> Common
    Common --> Modules
    ToolsPkg --> Core
    AgentsPkg --> ToolsPkg
```

---

## 3. Chi Tiết Kế Hoạch Triển Khai (Proposed Changes)

---

### Component 1: `src/core/` (Interfaces, Constants, Exceptions)

#### [NEW] `src/core/interfaces.py`
Chứa toàn bộ TypedDict, Dataclass và Abstract Base Class cốt lõi:
- `ToolPlan`: Cấu trúc dictionary nhận vào của một tool (`tool`, `args`).
- `ToolResult`: Cấu trúc kết quả trả về (`status`, `result`, `error`, `metadata`).
- `Decision`: Cấu trúc quyết định của Agent (`mode`, `tool`, `args`, `answer`, `type`, `reason`).
- `QuestionRecord`: Cấu trúc câu hỏi từ dataset (`id`, `business_id`, `question`, `type`).
- `SubmissionRecord`: Cấu trúc dòng dự đoán (`id`, `type`, `answer`).
- `BaseTool(ABC)`: Lớp trừu tượng cho tất cả các Tool:
  ```python
  class BaseTool(ABC):
      name: str
      description: str

      @abstractmethod
      def execute(self, store: BusinessStore, args: dict[str, Any], engine: QueryEngine) -> dict[str, Any]:
          """Thực thi tool và trả về dictionary kết quả chuẩn hóa."""
          pass
  ```
- `BaseLLMProvider(ABC)`: Interface chuẩn hóa cho Groq, vLLM, ChatGPT Web.

#### [NEW] `src/core/constants.py`
Tập trung toàn bộ hằng số toàn hệ thống:
- `SUPPORTED_METRICS`: `{"count_rows", "count_distinct", "sum", "avg", "min", "max", "sum_product", "sum_difference"}`
- `FILTER_OPERATORS`: `{"eq", "neq", "in", "not_in", "nin", "contains", "not_contains", "gt", "gte", "lt", "lte", "is_null", "not_null", "shift", "between"}`
- `RELATIVE_PERIODS`: `{"today", "yesterday", "this_week", "last_week", "this_month", "previous_month", "ytd", "as_of", "last_n_days", "month", "quarter", "year"}`
- `BANNER_PREFIXES`: `("sổ ", "bảng ", "danh sách ", "báo cáo ", "từ ngày ", "kỳ báo cáo", "trạng thái lọc")`
- `DATA_LIKE_REGEX`: Regex phát hiện mã đơn, ngày, giá tiền để loại trừ header giả.
- `ANSWER_TYPES`: `{"number", "percent", "string", "date", "boolean", "list", "table", "unanswerable", "abstain"}`

#### [NEW] `src/core/exceptions.py`
- `DataMateError`: Base exception của hệ thống.
- `ToolPlanError(DataMateError, ValueError)`: Lỗi khi plan không an toàn hoặc không hợp lệ.
- `ProviderError(DataMateError)`: Lỗi khi gọi LLM.
- `SandboxExecutionError(DataMateError)`: Lỗi khi thực thi Python sandbox.

---

### Component 2: `src/common/` (Utils & Thuật Toán Tổng Quát Hợp Lệ Rule 4)

#### [NEW] `src/common/readme_parser.py` (Giải pháp tổng quát thay cho hardcode quy đổi)
- Đọc nội dung file `README.md` của bất kỳ business nào được nạp vào.
- Dùng regex quét các mẫu quy đổi đơn vị:
  `r"(?:quy\s*đổi|đơn\s*vị|1)\s*:\s*1\s*([a-zA-ZÀ-ỹ\s]+)\s*=\s*(\d+(?:[.,]\d+)?)\s*([a-zA-ZÀ-ỹ\s]+)"`
- Trả về bảng quy đổi động `dict[tuple[str, str], float]` để `ConvertUnitsTool` sử dụng mà không cần biết đó là `dev_001` hay `dev_010`.

#### [NEW] `src/common/alias_matcher.py` (Giải pháp tổng quát thay cho `if dev_012`)
- Thuật toán tự động tìm bảng danh mục nhân sự (`Họ tên`, `Tên nhân viên`, `Thợ`).
- Tự động đối chiếu với các bảng giao dịch có cột nhân sự tương ứng.
- Chuẩn hóa tên theo token họ tên cuối cùng một cách tự động cho **mọi** business có dữ liệu tương tự.

#### [NEW] `src/common/text_utils.py`
- `normalize_ws_scalar(val)` / `normalize_ws_series(s)`: Chuẩn hóa khoảng trắng & NFC.
- `fold_text_scalar(val)` / `fold_text_series(s)`: Xóa dấu tiếng Việt, casefold (Rulebook §3 & §8).
- `sanitize_column_name(name)` / `sanitize_table_name(name)`: Chuẩn hóa tên cột SQLite.

#### [NEW] `src/common/dataframe_utils.py`
- `require_column(df, name)`: Tìm cột an toàn có hỗ trợ không dấu và fuzzy match.
- `strip_subtotal_rows(df, group_key)`: Nhận diện và xóa dòng tổng cộng/tạm tính.
- `apply_ffill(df, group_by, cols)`: Forward-fill an toàn trong nội bộ từng đơn hàng.
- `dedupe_exact_orders(df, order_key)`: Khử trùng dòng trùng theo Rulebook §8.
- `strip_negative_return_rows(df)`: Tách dòng trả hàng âm theo nghiệp vụ.

#### [NEW] `src/common/type_helpers.py`
- `to_datetime()`, `parse_datetime_scalar()`: Phân tích ngày tháng tiếng Việt đa định dạng.
- `to_money()`: Chuẩn hóa tiền tệ (VNĐ, k, tr, số âm).
- `to_qty()`: Chuẩn hóa số lượng.
- `round_half_up()`: Làm tròn chuẩn số học theo Rulebook.

---

### Component 3: `src/modules/tools/` (Tách rời 1,535 dòng `query_tools.py`)

Áp dụng **Strategy Pattern** và **Registry Pattern**:
Mỗi tool là một class độc lập kế thừa `BaseTool`:

```
src/modules/tools/
├── base.py                 # BaseTool, ToolContext
├── registry.py             # ToolRegistry (đăng ký và dispatch)
├── query_engine.py         # QueryEngine (base query, join, filters, shift, period)
├── catalog_tool.py         # CatalogTool ("catalog")
├── values_tool.py          # ValuesTool ("values")
├── resolve_entity_tool.py  # ResolveEntityTool ("resolve_entity")
├── lookup_tool.py          # LookupTool ("lookup")
├── aggregate_tool.py       # AggregateTool ("aggregate")
├── convert_units_tool.py   # ConvertUnitsTool ("convert_units" - dùng ReadmeUnitParser)
├── balance_tool.py         # BalanceTool ("balance")
├── compare_tool.py         # CompareTool ("compare")
├── ratio_tool.py           # RatioTool ("ratio")
├── rank_tool.py            # RankTool ("rank" - tự động loại bỏ khách lẻ)
├── debt_flow_tool.py       # DebtFlowTool ("debt_flow")
├── revenue_clean_tool.py   # RevenueCleanTool ("revenue_clean")
├── resolve_period_tool.py  # ResolvePeriodTool ("resolve_period")
└── __init__.py             # Export execute_tool, ToolPlanError, ToolRegistry
```

#### [NEW] `src/modules/tools/query_engine.py`
Chứa engine tính toán chung dùng cho các tool:
- `load_tables(store, args)`
- `apply_filters(df, filters)`
- `apply_period(df, period_spec)`
- `apply_shift(df, shift_spec)`
- `execute_base_query(store, args)`
- `compute_metric(df, metric_spec)`

#### [NEW] `src/modules/tools/registry.py`
```python
class ToolRegistry:
    _tools: dict[str, BaseTool] = {}

    @classmethod
    def register(cls, tool_cls: type[BaseTool]) -> None:
        instance = tool_cls()
        cls._tools[instance.name] = instance

    @classmethod
    def get(cls, name: str) -> BaseTool:
        if name not in cls._tools:
            raise ToolPlanError(f"Unsupported tool: {name!r}")
        return cls._tools[name]

    @classmethod
    def execute(cls, store: BusinessStore, plan: dict[str, Any]) -> dict[str, Any]:
        tool_name = plan.get("tool")
        args = plan.get("args", {})
        tool = cls.get(tool_name)
        return tool.execute(store, args, QueryEngine())
```

#### [MODIFY] `src/data/query_tools.py` (Facade tương thích ngược)
Thu gọn 1,535 dòng thành file 15 dòng:
```python
"""Backward-compatibility facade for src.modules.tools."""
from src.core.exceptions import ToolPlanError
from src.modules.tools.registry import ToolRegistry

execute_tool = ToolRegistry.execute
__all__ = ["execute_tool", "ToolPlanError", "ToolRegistry"]
```

---

### Component 4: `src/modules/profiler/` (Tách rời 473 dòng `profiler.py` & Loại Bỏ Hardcode `if dev_012`)

```
src/modules/profiler/
├── excel_loader.py         # detect_excel_header_row, load_excel_sheet_clean
├── csv_loader.py           # load_csv_clean
├── schema_summarizer.py    # summarize_df, compact_readme
├── normalizer.py           # Thuật toán chuẩn hóa tự động (thay thế hoàn toàn if dev_012)
├── compiler.py             # compile_business_bundle
└── __init__.py             # Export compile_business_bundle, load_excel_sheet_clean,...
```

#### [MODIFY] `src/data/profiler.py` (Facade tương thích ngược)
Re-export các hàm từ `src.modules.profiler`.
**Đặc biệt: Xóa hoàn toàn hàm `_apply_business_specific_cleanups` có chứa `if business_id == "dev_012"`**, thay thế bằng bước chuẩn hóa tự động trong `normalizer.py`.

---

### Component 5: `src/modules/agents/` (Tách rời chuỗi Prompt dài khỏi logic)

- Chuyển chuỗi `_TOOL_GUIDE`, `_DECISION_JSON_SCHEMA` và system instructions từ [src/agents/tool_agent.py](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/src/agents/tool_agent.py) vào thư mục:
  - `src/modules/agents/prompts/tool_guide.py`
  - `src/modules/agents/prompts/schemas.py`
- Giúp class `ToolAgent` chỉ tập trung vào nghiệp vụ: Gọi LLM $\rightarrow$ Phân tích JSON $\rightarrow$ Thực thi Tool qua `ToolRegistry` $\rightarrow$ Đóng gói vòng lặp ReAct $\rightarrow$ Xử lý fallback sandbox.

---

### Component 6: Tài Liệu Markdown Hướng Dẫn & Kiến Trúc

#### [NEW] `DataMate/docs/tools_reference.md`
Tài liệu toàn diện mô tả 12 công cụ:
| Tool | Mục đích | Tham số chính | Kiểu trả về |
| :--- | :--- | :--- | :--- |
| `catalog` | Liệt kê bảng, cột, số dòng | `{}` | `{tables: [...]}` |
| `values` | Xem danh sách giá trị phân biệt của cột | `table, column, limit` | `{values: [...]}` |
| `resolve_entity` | Fuzzy match tên thực thể (khách hàng, thuốc) | `table, column, query, threshold` | `{matches: [...]}` |
| `lookup` | Tra cứu 1 dòng dữ liệu cụ thể | `table, filters, columns` | `{row: {...}}` |
| `aggregate` | Tính toán chỉ số (sum, avg, count, min, max) | `tables, metric, filters, period` | `{value: number, rows: int}` |
| `convert_units` | Quy đổi đơn vị tính theo bảng hàng hóa | `table, qty_col, unit_col` | `{converted_qty: ...}` |
| `balance` | Tính cán cân thu - chi | `terms: [...]` | `{balance: number}` |
| `compare` | So sánh 2 kỳ hoặc 2 nhóm (delta, percent) | `left, right` | `{difference: ..., growth_pct: ...}` |
| `ratio` | Tính tỷ lệ phần trăm của 2 phép tính | `numerator, denominator` | `{ratio: float, percent: str}` |
| `rank` | Xếp hạng Top N thực thể theo chỉ số | `table, group_by, metric, limit, order` | `{ranking: [...]}` |
| `debt_flow` | Truy vết công nợ (phát sinh, đã trả, còn nợ) | `customer_id, period` | `{opening, added, paid, closing}` |
| `revenue_clean` | Doanh thu chuẩn hóa (khử hủy, hoàn tiền) | `period, exclude_status` | `{clean_revenue: number}` |
| `resolve_period` | Tính toán ngày bắt đầu / kết thúc theo Rulebook | `period_kind, as_of_date` | `{start_date, end_date}` |

*Mỗi tool có kèm ví dụ JSON request/response và các quy tắc ngoại lệ.*

#### [NEW] `DataMate/docs/pipeline_architecture.md`
Tài liệu kiến trúc hệ thống:
- Sơ đồ tuần tự (Sequence Diagram) và sơ đồ luồng (Flowchart) mô tả toàn trình:
  1. `CLI Launcher` (`run.py` $\rightarrow$ `src.app.cli::main`)
  2. `Pipeline Orchestration` (`src.app.pipeline::run_pipeline`)
  3. `Pre-compilation & Caching` (`compiler.py::compile_business_bundle` $\rightarrow$ `BusinessStore`)
  4. `Question Preprocessing` (`query_normalizer.py::normalize_vietnamese_query`)
  5. `Few-shot Routing` (`FewShotRouter::route`)
  6. `Agent Execution Loop` (`ToolAgent::solve` $\rightarrow$ `ToolRegistry::execute` $\rightarrow$ `BaseTool::execute`)
  7. `Verification & Fallback` (`verifier.py::verify_decision` $\rightarrow$ `sandbox.py::execute_python_plan`)
  8. `Sanitization & Submission Generation` (`sanitizer.py::sanitize_submission_record`)

---

### Component 7: Dọn Dẹp Các File `__init__.py` Thừa

- Rà soát các thư mục thuần túy logic nội bộ, xóa các `__init__.py` rỗng hoàn toàn.
- Chỉ giữ lại `__init__.py` ở các package cần cung cấp public API interface rõ ràng (`src/modules/tools/__init__.py`, `src/core/__init__.py`).

---

## 4. Kế Hoạch Kiểm Thử & Nghiệm Thu (Verification Plan)

### Automated Tests
1. **Kiểm tra hồi quy 100% test suite hiện tại:**
   ```powershell
   pytest DataMate/tests
   ```
   *Yêu cầu bắt buộc:* Tất cả 52 tests (49 passed, 3 skipped) phải tiếp tục pass tuyệt đối.
2. **Kiểm tra Rule 4 Compliance (Bắt buộc không còn hardcode):**
   ```powershell
   # Quét toàn bộ src, đảm bảo KHÔNG còn bất kỳ chuỗi dev_\d+ hay business_id == nào
   Get-ChildItem -Path "DataMate\src" -Recurse -File -Filter "*.py" | Select-String -Pattern "dev_\d+|business_id\s*==|question_id\s*=="
   ```
   *Yêu cầu bắt buộc:* Kết quả trả về phải là **RỖNG (0 kết quả)**.
3. **Kiểm thử Tool Registry mới:**
   ```powershell
   pytest DataMate/tests/test_tool_registry.py
   ```
4. **Kiểm thử CLI & Pipeline:**
   ```powershell
   python DataMate/run.py --help
   python DataMate/scripts/analysis/count_businesses.py
   ```

### Manual Verification
1. [src/data/query_tools.py](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/src/data/query_tools.py) giảm từ 1,535 dòng xuống dưới 30 dòng.
2. Cấu trúc [src/modules/tools/](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/src/modules/tools/) phân tách rõ ràng từng tool file dưới 150 dòng.
3. Kiểm tra tính đầy đủ của [docs/tools_reference.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/docs/tools_reference.md) và [docs/pipeline_architecture.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/docs/pipeline_architecture.md).
