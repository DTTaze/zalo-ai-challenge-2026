# Kế Hoạch Chuẩn Hóa & Refactor Schema Database Theo Từng Business (`dev_001` – `dev_014`)

Hướng triển khai dùng chung cho train, public và private test được trình bày trong [kế hoạch chuẩn hóa bằng code](datamate-code-refactor-plan.md), dựa trên khảo sát train ngày 10/11/2026. Tài liệu dưới đây ghi lại thiết kế refactor riêng của public test để đối chiếu.

> [!IMPORTANT]
> **Các quyết định thiết kế đã chốt:**
>
> 1. **Mỗi Business là 1 Database độc lập (`databases/refactored/dev_001.sqlite` .. `dev_014.sqlite`):** Đồng bộ trực tiếp vào pipeline [profiler.py](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/src/data/profiler.py) và [data_store.py](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/src/data/data_store.py).
> 2. **Ẩn hoàn toàn các bảng sheet tháng lẻ sau khi gộp:** Chỉ giữ lại **1 bảng giao dịch tổng hợp duy nhất** cho mỗi thực thể (kèm cột `Nguồn sheet`) để SLM không bị nhiễu.
> 3. **Đặt tên cột tính sẵn bằng tiếng Việt có dấu:** Đồng bộ 100% với tên cột gốc trong Excel (ví dụ: `Ngày chuẩn`, `Số lượng quy đổi`, `Đơn vị cơ bản`, `Hệ số quy đổi`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Định danh khách`, `Là khách lẻ`).
> 4. **Chỉ dẫn xuất từ dữ liệu có nguồn:** Mỗi bảng/cột chuẩn hóa phải có mapping tới file, sheet, cột nguồn hoặc công thức được rulebook/README cho phép. Thiếu dữ liệu phải được ghi nhận trong metadata; không thay bằng 0 hay tự tạo thông tin để đủ schema.
> 5. **Chuẩn hóa một lần, dùng chung kết quả:** Profiler tạo bundle chuẩn hóa; SQLite xuất và DuckDB nạp từ cùng bundle. Không chạy normalizer lần nữa trong `BusinessStore`. Dữ liệu nguồn được giữ nguyên; chỉ bỏ bảng sheet lẻ khỏi catalog chuẩn hóa.

---

## 1. Kiến Trúc Tổng Thể (End-to-End Schema Pipeline)

```mermaid
flowchart LR
    A["Raw Files (Excel / CSV / SQLite)<br/>163 Bảng phân mảnh theo Sheet"] --> B["Per-Sheet Preprocessor<br/>1. Xóa dòng Tổng cộng<br/>2. Forward-fill (ffill) theo HĐ/STT<br/>3. Gán năm từ tên Sheet<br/>4. Khử dòng trùng trong cùng HĐ (§8)"]
    B --> C["Table Consolidator<br/>Gộp các sheet tháng/năm<br/>& Loại bỏ bảng sheet lẻ"]
    C --> D["README & Rulebook Synchronizer<br/>1. Quy đổi đơn vị cơ bản (§10)<br/>2. Chuẩn hóa Khách & Loại trừ Khách lẻ (§3)<br/>3. Lan truyền Trạng thái & Công nợ (§1, §4)<br/>4. Cột đặc thù ngành (§6: Cà phê, Thuốc, VLXD, Mẹ&Bé, Sửa xe, ĐT)"]
    D --> E["Normalized Per-Business SQLite<br/>databases/refactored/dev_001..014.sqlite<br/>(Có PK, FK, Index cho DBeaver)"]
    D --> F["DataMate Profiler & DuckDB Store<br/>SLM truy vấn trực tiếp trên bảng đã gộp<br/>và cột tiếng Việt có dấu tính sẵn"]
```

---

## 2. Đối Chiếu Toàn Diện Với Rulebook (§1 – §10) & Các Cột Chuẩn Hóa Chung

Qua rà soát từng dòng của [rulebook.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md), hệ thống chuẩn hóa (`src/data/schema_normalizer.py`) sẽ thực thi và tạo sẵn các cột chuẩn sau đây:

### 2.1. Quy tắc Gộp Sheet & Khử Dòng Trùng ([Rulebook §8, dòng 157–162](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L157-L162))

- **Xử lý cô lập trên từng sheet trước khi nối (`Per-Sheet Isolation`):**
  1. Xóa dòng tổng cộng cuối sheet (`Tổng`, `Tổng cộng`, `Cộng`, `Subtotal`).
  2. Xác định ranh giới nhóm đơn từ cấu trúc thực tế của từng bảng. Chỉ fill khóa đơn xuống dòng tiếp theo khi README/cấu trúc nhóm xác nhận đó là dòng tiếp tục của đơn. Sau đó `ffill` các thuộc tính cấp đơn (`Ngày`, `Khách hàng`, `Kênh`, `Bớt`, `Thu máy cũ`, `Khách trả`, `Ghi chú`, trạng thái) **trong cùng nhóm đơn và cùng file/sheet**, tuyệt đối không fill toàn sheet qua ranh giới đơn. Ô trống ở đơn mới không được kế thừa đơn trước; riêng `Bớt`/`Thu máy cũ` của `dev_011`/`dev_014` không có giá trị trong nhóm thì bằng 0 theo README. Bảng mỗi dòng là sự kiện độc lập không áp dụng fill cấp đơn mặc định.
  3. Điền năm mặc định từ tên sheet/file cho các ô ngày không ghi năm (`DD/MM`), sau đó chuẩn hóa về `Ngày chuẩn` (`YYYY-MM-DD`).
  4. Lưu `Nguồn file`, `Nguồn sheet`, `Dòng nguồn` để truy vết (nhiều file có cùng tên sheet); sau gộp, bỏ bảng sheet tháng lẻ khỏi database/catalog chuẩn hóa, không xóa file nguồn. Khi khử trùng, so các ô nghiệp vụ, không đưa mã dòng truy vết vào điều kiện so sánh.
- **Phân biệt rõ khử trùng có Mã đơn và không có Mã đơn (Rulebook §8, dòng 160–161):**
  - **Bảng CÓ ghi theo đơn (`Mã đơn`, `Mã HĐ`, `Mã giao dịch`, `Bill`, `STT`, `HĐ`):** Hai dòng của **cùng một đơn** giống nhau ở mọi ô là lỗi xuất file $\rightarrow$ **khử trùng, chỉ giữ 1 dòng**. Hai dòng giống nhau của hai đơn khác nhau là 2 lần bán $\rightarrow$ giữ cả hai.
  - **Bảng KHÔNG ghi theo đơn (điển hình là `SoSuaXe` của `dev_012`, hoặc bảng `ChiPhi`/`ThuChi` không có mã phiếu):** Mỗi dòng là một lần ghi độc lập; hai dòng giống nhau trong cùng file **vẫn tính cả hai** $\rightarrow$ **TUYỆT ĐỐI KHÔNG khử trùng (no deduplication)** trên các bảng này!
- **Đánh dấu dòng đầu đơn (`Là dòng đầu đơn` = `1`/`0`):**
  - Với các bảng gộp ô theo `STT`/`HĐ` (`dev_011`, `dev_013`, `dev_014`), sau khi `ffill` các cột tiền cấp đơn (`Bớt`, `Thu máy cũ`, `Khách trả`), gán `Là dòng đầu đơn = 1` ở dòng đầu tiên của mỗi đơn và `0` ở các dòng sau để khi cộng tổng cấp đơn không bị nhân bội.

### 2.2. Quy tắc Đơn Hàng, Doanh Thu & Trạng Thái ([Rulebook §1, dòng 11–20](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L11-L20))

- **`Trạng thái chuẩn`:** Chỉ nhận 1 trong 4 giá trị: `'hoàn thành'`, `'huỷ'`, `'trả hàng'`, `'đang giao'`.
  - Lan truyền ở **cấp đơn hàng**: Nếu một đơn có bất kỳ phần nào trả hàng (dòng âm trong `dev_004`, cột `Số lượng trả > 0` ở `DonHang_Lo` trong `dev_005`, bảng `tra_hang` trong `dev_006`, hoặc `Ghi chú` ghi trả lại/đổi trả trong `dev_011`/`dev_013`/`dev_014`), **toàn bộ các dòng của đơn đó** đều nhận `Trạng thái chuẩn = 'trả hàng'` (kể cả khi ngày trả diễn ra sau `as_of_date`, theo dòng 5 & 13).
- **`Đơn hợp lệ` (`1` / `0`):**
  - Nhận giá trị `1` khi `Trạng thái chuẩn IN ('hoàn thành', 'đang giao')` (tức là đơn **không huỷ** và **không trả hàng**).
- **`Thành tiền dòng hàng` (`REAL`):**
  - Theo dòng 16: Doanh thu một đơn là tổng thành tiền các dòng hàng (đã trừ chiết khấu trên từng dòng), **không** trừ giảm giá trên cả đơn (voucher, điểm, bớt cả đơn), **không** cộng VAT, **không** gồm phí giao hàng (`Phí ship`).
  - Cột `Thành tiền dòng hàng` được tính sẵn đúng bằng doanh thu hàng hóa hợp lệ của dòng đó (nếu là dòng Voucher/Dùng điểm/Phí ship của `dev_013` hoặc dòng âm trả hàng của `dev_004` thì `Thành tiền dòng hàng = 0`).
- **`Hình thức thanh toán chuẩn`:**
  - Chuẩn hóa theo hình thức ghi ngay trên đơn (`'Tiền mặt'`, `'Chuyển khoản'`, `'Thẻ'`, `'Ví điện tử'`, `'COD'`, `'Ghi nợ'`). Đơn `COD` tách riêng, không gộp vào `'Tiền mặt'`; đơn ghi nợ/trả góp không tính vào tiền mặt/chuyển khoản kể cả khi trả nợ về sau (dòng 17).

### 2.3. Quy tắc Thời Gian, Ca Bán & Giờ Cao Điểm ([Rulebook §2 & §3, dòng 28–40, 60](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L28-L40))

- **`Ngày chuẩn` (`TEXT`):** Định dạng `YYYY-MM-DD` (dựa trên **ngày đặt hàng** đối với bảng bán hàng).
- **`Tháng chuẩn` (`TEXT`):** Định dạng `YYYY-MM` (phục vụ trực tiếp các câu hỏi trả lời theo tháng).
- **`Thứ trong tuần` (`INTEGER`):** `2` (Thứ Hai) $\rightarrow$ `7` (Thứ Bảy), `8` (Chủ Nhật).
- **`Giờ tạo đơn` (`INTEGER`, `0..23`) & `Ca bán` (`TEXT`):**
  - Với mọi bảng có thông tin giờ tạo đơn: trích xuất `Giờ tạo đơn` (số nguyên `0..23` dùng trực tiếp để tìm **Giờ cao điểm** theo dòng 60) và `Ca bán` (`'Ca sáng'` từ `06:00–13:59`, `'Ca chiều'` từ `14:00–21:59`, `'Ca khác'` cho các giờ còn lại theo dòng 39).

### 2.4. Quy tắc Xác Định Khách Hàng & Loại Trừ Khách Lẻ ([Rulebook §1 & §3, dòng 18, 51, 54–56](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L51))

- **`Là khách lẻ` (`1` / `0`):**
  - Bằng `1` nếu đơn không có mã khách (ở shop có mã khách) hoặc tên khách là `'khách lẻ'`, `'lẻ'`, `'kl'`, `'khách vãng lai'`, hoặc để trống (sau khi đã `ffill` cấp đơn).
- **`Định danh khách` (`TEXT`):**
  - Bằng `NULL` nếu `Là khách lẻ == 1`. `GROUP BY` trong SQL và pandas với `dropna=False` vẫn giữ nhóm NULL; mọi thao tác đếm/xếp hạng/lập bảng theo khách phải lọc rõ `Là khách lẻ = 0 AND Định danh khách IS NOT NULL` trước khi nhóm. Không áp dụng bộ lọc này cho tổng doanh thu hoặc tổng công nợ của shop.
  - Ở shop **có mã khách** (`dev_003`, `dev_004`, `dev_006`, `dev_008`, `dev_010`): `Định danh khách` lấy từ cột mã khách thực tế (ví dụ `Mã người mua` ở `dev_008`); hai mã trùng tên vẫn là 2 khách độc lập. Lấy `Tên khách chuẩn` từ danh mục nếu có, nếu không thì từ tên ghi trên đơn; không giả định mọi shop đều có danh mục khách.
  - Ở shop **không có mã khách** (`dev_001`, `dev_002`, `dev_005`, `dev_007`, `dev_009`, `dev_011`, `dev_013`, `dev_014`): `Định danh khách` là tên khách đã chuẩn hóa khoảng trắng/chữ hoa thường. Riêng `dev_005` dùng `Tên khách hàng`, không yêu cầu `Mã khách` hay bảng danh mục khách.
- **`Nhóm khách chuẩn` (`TEXT`):**
  - Theo dòng 18: Đơn khách vãng lai / khách lẻ **không thuộc nhóm nào, kể cả nhóm `lẻ`** $\rightarrow$ Gán `Nhóm khách chuẩn = NULL` cho mọi đơn có `Là khách lẻ == 1`.

### 2.5. Quy tắc Quy Đổi Đơn Vị Cơ Bản & Xếp Hạng Mặt Hàng ([Rulebook §3 & §10, dòng 46–50, 194](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L46-L50))

- **`Hệ số quy đổi` (`REAL`), `Số lượng quy đổi` (`REAL`), `Đơn vị cơ bản` (`TEXT`):**
  - Mọi dòng bán hàng, nhập hàng, tồn kho đều được nhân sẵn về **đơn vị cơ bản** (đơn vị nhỏ nhất shop đếm) dựa trên bảng quy đổi hoặc quy tắc trong `README.md`. Đơn vị không có dòng quy đổi nào thì `Hệ số quy đổi = 1.0`.
  - Phục vụ trực tiếp câu hỏi **Bán chạy nhất** (luôn xếp theo tổng `Số lượng quy đổi`, dòng 48) và **Bán được bao nhiêu \<đơn vị\>** (chỉ cộng `Số lượng quy đổi` của các mặt hàng có `Đơn vị cơ bản == <đơn vị>`, dòng 49).
- **`Là mặt hàng` (`1` / `0`):**
  - Theo dòng 46: Dòng `'Phí phục vụ'` (`dev_007`, `dev_008`), `'Phí ship'`, `'Voucher'`, `'Dùng điểm'` (`dev_013`) nhận `Là mặt hàng = 0` để không bị đếm hoặc xếp hạng vào mặt hàng, trong khi `'Phí phục vụ'` vẫn có `Thành tiền dòng hàng > 0` để tính vào doanh thu đơn theo đúng dòng 46.

### 2.6. Quy tắc Công Nợ ([Rulebook §4, dòng 64–71](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L64-L71))

- **`Được tính công nợ` (`1` / `0`):**
  - Bằng `1` nếu đơn **không huỷ** (`Trạng thái chuẩn != 'huỷ'`, lưu ý: **đơn trả hàng vẫn tính nếu còn nợ** theo dòng 66) **VÀ** không phải đơn `COD` hay đơn bán qua sàn `TMĐT` (`Shopee`, `Tiktok`, `Lazada`... theo dòng 69).
- **Trong các bảng Phiếu Thu / Trả Nợ / Trả Góp có thật trong nguồn (`dev_003`, `dev_004`, `dev_010`, `dev_014`):**
  - Join nhiều-một với bảng cấp đơn có khóa duy nhất (§2.8), lấy ngày đặt và trạng thái để tạo `Là trả nợ sau ngày mua` (`1` nếu `Ngày trả > Ngày đặt` trên đơn ghi nợ không huỷ; `0` nếu trả cùng ngày mua theo dòng 71). Không join khoản thu trực tiếp vào bảng dòng hàng.
  - Giữ ngày và số tiền của từng lần thanh toán để lọc `Ngày trả <= as_of_date`; số dư nợ là kết quả tính tại ngày hỏi, không phải một cột cố định đúng cho mọi ngày.
  - `dev_008` không có sổ thanh toán: `Note` chỉ là tình trạng nợ cuối ngày cuối dữ liệu theo README. Gắn mốc hiệu lực cho `Tiền nợ ghi chú`; không suy lịch sử trả nợ hay số dư tại ngày khác nếu không đủ dữ liệu.

### 2.7. Quy tắc Giá Vốn & Lãi Gộp ([Rulebook §5, dòng 80, 84–86](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L80-L86))

- **`Giá vốn dòng` (`REAL`) & `Lãi gộp dòng` (`REAL`):**
  - Theo dòng 85: Nếu trên dòng bán có ghi sẵn cột giá vốn (`dev_003`: `Giá vốn lúc bán`), thì giá vốn đó là cho **1 đơn vị bán** (cùng đơn vị với đơn giá) $\rightarrow$ `Giá vốn dòng = Số lượng bán * Giá vốn lúc bán` (tuyệt đối không nhân thêm hệ số quy đổi hay tự tính lại từ phiếu nhập!).
  - Nếu dòng bán không ghi giá vốn mà lấy từ bảng Danh mục hàng (`dev_001`: `Giá vốn` cho 1 đơn vị cơ bản) $\rightarrow$ `Giá vốn dòng = Số lượng quy đổi * Giá vốn danh mục`.
  - `Lãi gộp dòng = Thành tiền dòng hàng - Giá vốn dòng`.

### 2.8. Khóa, Mức Chi Tiết Của Bảng & An Toàn Khi Join

- Mỗi bảng phải khai báo một dòng đại diện cho gì: dòng hàng, đơn, lần thanh toán, lô nhập, kỳ góp hay lượt bảo hành. Chỉ coi `STT` là khóa đơn khi nguồn xác nhận; `STT` thứ tự dòng không phải mã đơn.
- Tạo bảng/view `DonHang_Chuan` cho business cần liên kết cấp đơn, đúng một dòng cho mỗi `Khóa đơn`. Dùng mã gốc nếu duy nhất toàn business; nếu mã lặp theo kỳ thì xác định khóa ghép từ phạm vi mã đã kiểm chứng. Liên kết sổ phụ phải cùng quy ước; không tự đoán khi tham chiếu mơ hồ.
- Thuộc tính đơn phải nhất quán sau lan truyền trạng thái. Giá trị cấp đơn lặp trên các dòng hàng được lấy một lần, không cộng; giá trị cấp dòng mới được cộng. Xung đột thuộc tính phải được báo lỗi chất lượng dữ liệu, không tùy ý lấy dòng đầu.
- `PhieuThu`, `thanh_toan`, `ThuMayCu` và sổ nợ/góp chỉ join nhiều-một với `DonHang_Chuan`. Kiểm tra tính duy nhất phía đơn, số dòng và tổng tiền phía sự kiện trước/sau join; dùng `validate='many_to_one'` hoặc kiểm tra tương đương. Tham chiếu không khớp phải được giữ trong báo cáo lỗi, không bị mất do inner join.
- Join danh mục/quy đổi dùng đầy đủ khóa sản phẩm và đơn vị; bảng trả hàng chỉ dùng tập mã đơn hoặc kết quả tổng hợp theo đơn để gắn cờ, tránh nhân dòng bán. Mỗi PK/FK/index phải chỉ rõ cột và phạm vi duy nhất; số bảng ở §3 chưa bao gồm view/bảng kỹ thuật cấp đơn.

### 2.9. Dữ Liệu Thiếu, NULL & Mốc Thời Gian

- Phân biệt NULL hợp lệ (khách lẻ, size/biển số không ghi), thiếu thông tin để trả lời (giá nhập không phát hành), và lỗi parse/join. Chỉ loại cuối là lỗi triển khai phải sửa; không ép mọi NULL thành 0.
- Metadata ghi khả năng trả lời và mốc hiệu lực của các số dư tồn/nợ. `as_of_date` được áp dụng lúc truy vấn cho sự kiện nhập, bán, trả tiền và lịch đến hạn; không dùng số dư cuối dữ liệu như số dư của mọi ngày. Ngoại lệ trạng thái huỷ/trả hàng vẫn theo rulebook §1, kể cả phiếu trả sau ngày hỏi.
- Các chỉ tiêu cần trường không được phát hành phải trả `unanswerable` theo §7; không để phép `SUM` bỏ NULL rồi trả 0 hoặc một tổng thiếu. Ngày nguồn không hợp lệ phải báo lỗi; chỉ clamp cuối tháng khi sinh mốc lịch theo quy tắc được xác định.

---

## 3. Thiết Kế Schema & Bảng Chuẩn Hóa Cho Từng Business (`dev_001` – `dev_014`)

### 3.1. `dev_001` — Tạp hóa ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_001/README.md))

- **Bảng chuẩn hóa (3 bảng):**
  1. `Danh_sach_hang_hoa` (PK: `Mã hàng hóa`): Giữ nguyên các cột gốc, bổ sung `Đơn vị cơ bản`.
  2. `Quy_doi_don_vi` (Bảng mới trích xuất từ 76 quy tắc trong `README.md`: `Mã hàng hóa`, `Tên hàng hóa`, `Đơn vị bán`, `Hệ số quy đổi`, `Đơn vị cơ bản`).
  3. `So_chi_tiet_ban_hang` (FK $\rightarrow$ `Danh_sach_hang_hoa`):
     - Cột bổ sung: `Ngày chuẩn`, `Tháng chuẩn`, `Thứ trong tuần`, `Giờ tạo đơn`, `Ca bán`, `Mã hàng hóa`, `Nhóm hàng hóa`, `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`, `Giá vốn đơn vị`, `Giá vốn dòng`, `Lãi gộp dòng`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Là khách lẻ`, `Định danh khách`, `Hình thức thanh toán chuẩn`.

### 3.2. `dev_002` — Quán Cà phê ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_002/README.md))

- **Xóa bỏ 17 bảng tháng lẻ (`BanHang_T1_2025` .. `BanHang_T5_2026`), chỉ giữ 2 bảng chuẩn:**
  1. `DanhSachQuyDoi` (PK: `Tên sản phẩm`).
  2. `BanHang` (Gộp 17 sheet tháng, khử dòng trùng trong cùng `Mã đơn hàng` theo §8, và **tách dòng Topping** theo [Rulebook §6 Cà phê, dòng 96–97](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L96-L97)):
     - Mỗi dòng dạng `"Trà đào (L) + 2 Trân châu trắng (10000)"` (SL = 1, Tổng tiền = 45.000) được tách thành:
       - Dòng món chính: `Tên sản phẩm = 'Trà đào (L)'`, `Tên món gốc = 'Trà đào'`, `Size = 'L'`, `Loại mục = 'Món chính'`, `Số lượng = 1`, `Tổng tiền = 35000`, `Thành tiền dòng hàng = 35000`, `Là dòng đầu mục = 1`.
       - Dòng topping tách riêng: `Tên sản phẩm = 'Trân châu trắng'`, `Tên món gốc = 'Trân châu trắng'`, `Size = NULL`, `Loại mục = 'Topping'`, `Số lượng = 2`, `Tổng tiền = 10000`, `Thành tiền dòng hàng = 10000`, `Là dòng đầu mục = 0`.
     - Join sẵn `DanhSachQuyDoi` để có `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`.
     - Đầy đủ các cột: `Ngày chuẩn`, `Tháng chuẩn`, `Giờ tạo đơn`, `Ca bán`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Là khách lẻ`, `Định danh khách`, `Nguồn sheet`.

### 3.3. `dev_003` — Tạp hóa / Nước ép ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_003/README.md))

- **Xóa 2 bảng năm lẻ (`BanHang_TongHop_2025__BanHang`, `2026`), chuẩn hóa thành 10 bảng nghiệp vụ:**
  1. `BanHang` (Gộp 2 năm 2025 & 2026, khử trùng theo `Mã HĐ`):
     - Join `HangHoa`, `DonViQuyDoi`, `KhachHang` để có: `Nhóm hàng`, `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`, `Giá vốn dòng` (`Số lượng * Giá vốn lúc bán` theo đúng §5 dòng 85), `Lãi gộp dòng`, `Ngày chuẩn`, `Tháng chuẩn`, `Giờ tạo đơn`, `Ca bán`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Là khách lẻ`, `Định danh khách`, `Nhóm khách chuẩn`, `Được tính công nợ`.
  2. `NhapHang`: Bổ sung `Ngày chuẩn`, `Tháng chuẩn`, `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`, `Phiếu hợp lệ`.
  3. `PhieuThu`: Join nhiều-một với `DonHang_Chuan` được dẫn xuất từ `BanHang`, theo khóa đơn ánh xạ từ `Mã HĐ`, để có `Ngày đặt đơn`, `Là trả nợ sau ngày mua` (§4 dòng 71); bảo toàn số dòng và tổng tiền phiếu thu.
  4. Các bảng danh mục/vệ tinh chuẩn hóa ngày & kiểu số: `HangHoa`, `KhachHang`, `DonViQuyDoi`, `LichSuGia`, `ChiPhi`, `TonKho`, `BaoCaoCa`.

### 3.4. `dev_004` — Cửa hàng Vật liệu Xây dựng ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_004/README.md))

- **Xóa toàn bộ các bảng sheet lẻ của `SoBanHang`; các bảng nghiệp vụ dự kiến dưới đây, chốt số lượng theo manifest nguồn:**
  1. `DanhMuc` (PK: `Ma hang`): Bổ sung quy tắc `1 bó = 10 cây` cho 3 mã ống PVC Bình Minh (`D32`, `D50`, `D90` cây 4m) từ `README.md`.
  2. `SoBanHang` (Gộp tất cả sheet tháng của `SoBanHang.xlsx`):
     - Đánh dấu `Là dòng âm trả hàng` (`1` nếu `SL bán < 0`).
     - Lan truyền cấp đơn (`Ma don`): Mọi `Ma don` có dòng `SL bán < 0` hoặc trạng thái trả hàng đều nhận `Trạng thái chuẩn = 'trả hàng'`, `Đơn hợp lệ = 0` trên **tất cả các dòng của đơn đó** (§1 dòng 11).
     - Bổ sung `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`, `Nhóm hàng`, `Ngày chuẩn`, `Tháng chuẩn`, `Giờ tạo đơn`, `Ca bán`, `Là khách lẻ`, `Định danh khách`, `Được tính công nợ`.
  3. `SoGiaoHang` (nếu tách đợt giao hoặc trên sổ bán hàng có cột đợt giao theo §6 dòng 112): Chuẩn hóa `Ngày giao chuẩn`, `Tháng giao chuẩn` để đếm chính xác số đợt giao trong tháng (kể cả đợt của đơn sau đó trả hàng).
  4. `SoNhapHang`, `PhieuThu` (có `Là trả nợ sau ngày mua`), `CongNo`, `KhachHang`, `BangGia`.

### 3.5. `dev_005` — Nhà thuốc ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_005/README.md))

- **Gộp 17 bảng tháng (`BanHang_Thang01_2025` .. `Thang05_2026`), chuẩn hóa thành 7 bảng nghiệp vụ:**
  1. `DanhSachSanPham` (PK: `Mã SKU`): Join nhiều-một với `DanhSachThuoc` theo `Mã SKU` để có `Hoạt chất`, `Là thuốc kê đơn` (`1` nếu kê đơn, `0` cho sản phẩm còn lại theo §6 dòng 103), `Đơn vị cơ bản` từ cột `Đơn vị`. `DanhSachThuoc` không có cột `Hàm lượng`; không giả định join có thể cung cấp cột này.
  2. `DanhSachQuyDoi` (Đã tính sẵn hệ số nhân lũy kế bắc cầu `thùng -> hộp -> vỉ -> viên` về `Đơn vị cơ bản`).
  3. `BanHang` (Gộp 17 bảng tháng, khử trùng trong cùng `Mã đơn hàng`):
     - Kiểm tra chéo với `DonHang_Lo`: Nếu `Mã đơn hàng` có tổng `Số lượng trả > 0` trong `DonHang_Lo`, gán `Trạng thái chuẩn = 'trả hàng'` và `Đơn hợp lệ = 0` cho toàn bộ đơn đó (§1 dòng 11).
     - Join `DanhSachSanPham` theo `Tên sản phẩm` đã kiểm tra ánh xạ duy nhất và `DanhSachQuyDoi` theo sản phẩm + đơn vị bán để có `Mã SKU`, `Loại sản phẩm`, `Hoạt chất`, `Là thuốc kê đơn`, `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`, `Ngày chuẩn`, `Tháng chuẩn`.
     - `Là khách lẻ` và `Định danh khách` lấy từ `Tên khách hàng`; nguồn không có mã khách hay nhóm khách. Nếu schema chung cần `Nhóm khách chuẩn`, để NULL và đánh dấu thiếu nguồn, không tự suy nhóm từ tên.
  4. `LoHang_ChiTiet` (một dòng/mã lô): Dẫn xuất từ `DonNhapHang_ChiTiet` join nhiều-một với `DonNhapHang` theo `Mã đơn nhập`; giữ `Mã SKU`, `Mã lô`, `Ngày nhập chuẩn`, `Hạn dùng chuẩn`, `Số lượng nhập` (đã là đơn vị cơ bản). Giữ `DonHang_Lo` riêng để tính biến động lô tại ngày hỏi; không lưu một số tồn cuối dữ liệu rồi dùng cho mọi `as_of_date`.
     - Nguồn **không có giá nhập**. `Giá nhập đơn vị cơ bản` và `Tiền vốn lô tồn`, nếu có trong schema chung, phải NULL kèm metadata không đủ dữ liệu; câu hỏi tiền vốn lô trả `unanswerable`. Không suy giá nhập từ giá bán.
  5. `DonHang_Lo`, `DonNhapHang`, `DonNhapHang_ChiTiet`: Giữ đúng các bảng nguồn, chuẩn hóa ngày/kiểu số. Không tạo `PhieuNhapKho` hay `KiemKeKho` như thể chúng tồn tại trong bộ dữ liệu.

### 3.6. `dev_006` — Nhà thuốc POS ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_006/README.md))

- **Bổ sung cột chuẩn hóa vào các bảng POS & tạo bảng tổng hợp `BanHang_ChiTiet`:**
  1. `BanHang_ChiTiet` (Bảng tổng hợp join sẵn `chi_tiet_don` + `don_hang` + `san_pham` + `thong_tin_thuoc` + `khach_hang` + `nhan_vien` + `don_vi_sp` + kiểm tra trả hàng từ `tra_hang`):
     - Có đầy đủ: `Ngày chuẩn`, `Tháng chuẩn`, `Giờ tạo đơn`, `Ca bán`, `Trạng thái chuẩn` (`'trả hàng'` nếu có phiếu trong `tra_hang`), `Đơn hợp lệ`, `Hệ số quy đổi` (lũy kế về đơn vị cơ bản), `Số lượng quy đổi`, `Đơn vị cơ bản`, `Hoạt chất`, `Là thuốc kê đơn`, `Là khách lẻ`, `Định danh khách`, `Nhóm khách chuẩn`, `Thành tiền dòng hàng`, `Giá vốn dòng`, `Lãi gộp dòng`.
  2. `LoHang_ChiTiet` (Join sẵn `lo_hang` + `san_pham` + `don_vi_sp` + `chi_tiet_nhap`): Tính sẵn `Hạn dùng chuẩn`, `Số lượng tồn quy đổi`, `Tiền vốn lô tồn` (theo đúng giá nhập của lô đó quy về đơn vị cơ bản, §6 dòng 104).
  3. Giữ nguyên 17 bảng gốc (đã bổ sung cột `Ngày chuẩn` và `Số lượng quy đổi`) để tương thích mọi câu lệnh SQL.

### 3.7. `dev_007` — Nhà hàng / Quán nhậu ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_007/README.md))

- **Bảng chuẩn hóa (4 bảng):**
  1. `danh_muc_hang` (PK: `Mã hàng`).
  2. `quy_doi_don_vi` (Bảng mới từ 7 quy tắc trong `README.md`: `1 thùng = 24 lon/chai`, `Bia Sài Gòn Lager chai: 1 két = 20 chai`).
  3. `chi_tiet_hoa_don` (Xóa 3 cột rỗng `Nội dung`, `Giới tính`, `Trạng thái HĐĐT`; khử dòng trùng trong cùng mã hóa đơn):
     - Cột bổ sung: `Ngày chuẩn`, `Tháng chuẩn`, `Giờ tạo đơn`, `Ca bán`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Là mặt hàng` (`0` nếu `Tên hàng == 'Phí phục vụ'`, `1` cho các món ăn/đồ uống theo §3 dòng 46), `Nhóm hàng`, `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`, `Là khách lẻ`, `Định danh khách`.
  4. `chi_tiet_nhap_hang`: Bổ sung `Ngày chuẩn`, `Tháng chuẩn`, `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản` (quy từ thùng/két về lon/chai để trừ bán theo §5 dòng 79).

### 3.8. `dev_008` — Nhà hàng / Quán nhậu ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_008/README.md))

- **Xóa 2 bảng lẻ `ChiTietHoaDon_1` & `2`, chuẩn hóa thành 4 bảng:**
  1. `DanhMucHang` (PK: `Mã sản phẩm bán`, tên hàng ở `Hàng`): Giữ cột `DVT`, `Giá vốn`, `Tồn thực`; tồn thực có mốc cuối ngày cuối dữ liệu theo README.
  2. `QuyDoiDonVi` (Bảng mới từ 8 quy tắc trong `README.md`: `1 thùng = 24 lon`, `1 két = 20 chai`).
  3. `ChiTietHoaDon` (Gộp `ChiTietHoaDon_1` & `2`, khử dòng trùng trong cùng `Bill`):
     - Cột bổ sung: `Ngày chuẩn`, `Tháng chuẩn`, `Giờ tạo đơn`, `Ca bán`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Là mặt hàng` (`0` cho `'Phí phục vụ'`), `Nhóm hàng`, `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`, `Là khách lẻ`, `Định danh khách`, `Tiền nợ ghi chú` (trích xuất từ `Note`), `Được tính công nợ`.
  4. `ChiTietNhapHang`: Bổ sung `Ngày chuẩn`, `Tháng chuẩn`, `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`. `Mã phiếu nhập` là khóa nhóm phiếu; `STT` chỉ là số thứ tự dòng, không dùng làm khóa phiếu.

### 3.9. `dev_009` — Danh sách Hóa đơn CSV ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_009/README.md))

- **Bảng chuẩn hóa (1 bảng):**
  1. `danh_sach_hoa_don`: Bổ sung `Ngày chuẩn`, `Tháng chuẩn`, `Thứ trong tuần`, `Giờ tạo đơn`, `Ca bán`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Là khách lẻ`, `Định danh khách`, `Được tính công nợ`, và ép kiểu `REAL` cho toàn bộ cột tiền.

### 3.10. `dev_010` — Cửa hàng Mẹ và Bé CSV ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_010/README.md))

- **Bảng chuẩn hóa (6 bảng):**
  1. `quy_doi_don_vi` (Bảng mới từ 21 quy tắc trong `README.md`: `1 thùng = 4 gói`, `1 lốc = 4 gói`, `1 thùng = 6 hộp`...).
  2. `chi_tiet_don` (Join sẵn `don_hang`, `san_pham`, `khach_hang`, `quy_doi_don_vi`):
     - Có sẵn: `Ngày chuẩn`, `Tháng chuẩn`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Tên sản phẩm`, `Nhóm hàng`, `Thương hiệu`, `Số / Size` (lấy đúng từ danh mục theo §6 dòng 119), `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`, `Là khách lẻ`, `Định danh khách`, `Thành tiền dòng hàng`.
  3. `don_hang`, `san_pham`, `khach_hang`, `thanh_toan` (có `Là trả nợ sau ngày mua`).

### 3.11. `dev_011` — Cửa hàng Điện thoại ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_011/README.md))

- **Bảng chuẩn hóa (2 bảng):**
  1. `GhiTat` (PK: `Viết tắt`): Bổ sung cột `Dòng máy` (phần tên trước `…GB`, hoặc cả tên nếu không có `…GB` theo §6 dòng 140) và `Hãng` (`'Apple'` cho `iPhone`, ngược lại lấy từ đầu tiên).
  2. `SoBanHang` (Thực hiện `ffill` cấp đơn theo `STT`, khử dòng trùng trong cùng `STT`):
     - Join sẵn `GhiTat`: `Tên đầy đủ`, `Loại hàng` (`'máy mới'`, `'máy cũ'`, `'phụ kiện'`), `Dòng máy`, `Hãng`, `Giá niêm yết`.
     - Phân tích `Ghi chú` để tạo: `Trạng thái chuẩn`, `Đơn hợp lệ`, `Là dòng đầu đơn` (`1`/`0`), `Khách phải trả đơn`, `Tiền còn nợ đơn`, `Được tính công nợ`, `Là khách lẻ`, `Định danh khách`, `Ngày chuẩn`, `Tháng chuẩn`.

### 3.12. `dev_012` — Tiệm Sửa xe ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_012/README.md))

- **Xóa 14 bảng sheet tháng lẻ (`SoSuaXe__T7-2025` .. `T8-2026`), chỉ giữ 2 bảng chuẩn:**
  1. `DanhSachTho` (PK: `Họ tên`).
  2. `SoSuaXe` (Gộp 14 sheet tháng; **KHÔNG khử dòng trùng** vì bảng không ghi theo mã đơn theo đúng [Rulebook §8 dòng 161](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L161)):
     - `Ngày chuẩn` (`YYYY-MM-DD`), `Tháng chuẩn` (`YYYY-MM`), `Thứ trong tuần`.
     - `Thợ` (đã chuẩn hóa 100% về 4 họ tên đầy đủ trong `DanhSachTho`), `Tỉ lệ hoa hồng`, `Tiền hoa hồng`.
     - `Là bảo hành` (`1` nếu `Tiền == 0` hoặc `Ghi chú` có bảo hành, `0` nếu phiếu có thu tiền), `Có thu tiền` (`1 - Là bảo hành`).
     - Tách cột `Xe` thành `Dòng xe` (chuẩn hóa tên dòng xe theo §6 dòng 128) và `Biển số` (`NULL` nếu xe không ghi biển số, phục vụ đếm số chiếc xe và tìm xe khách quen theo dòng 128, 131).
     - Các cờ công việc theo đúng [Rulebook §6 Sửa xe, dòng 127](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/rulebook.md#L127) (**chỉ bật `= 1` khi `Là bảo hành == 0`**, vì phiếu bảo hành không tính là lượt làm việc đó):
       - `Làm nhớt máy` (`1` khi có `'nhớt'` ghi trơn hoặc `'nhớt máy'`, không tính `'nhớt láp'`/`'nhớt hộp số'`).
       - `Làm nhớt láp` (`1` khi có `'nhớt láp'` / `'nhớt hộp số'`).
       - `Làm thay ruột` (`1` khi có `'ruột'` ghi trơn hoặc `'thay ruột'`/`'thay săm'`, không tính `'vá'`).
       - `Làm vá ruột` (`1` khi có `'vá'`).
       - `Làm sửa điện` (`1` khi có `'sửa điện'`/`'làm điện'`, **không** tính `'thay bóng đèn'` hay `'thay ắc quy'`/`'bình'`).

### 3.13. `dev_013` — Tiệm Mẹ và Bé ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_013/README.md))

- **Xóa toàn bộ 18 bảng sheet tháng lẻ của `BanHang_2025` & `BanHang_2026`, chuẩn hóa thành 5 bảng:**
  1. `DanhMuc` (PK: `Mã SP`): Tách `Quy đổi` thành `Đơn vị lớn`, `Hệ số quy đổi`, `Đơn vị cơ bản`. Giữ nguyên cột `Số / Size` (ô trống để `NULL`, không tự suy từ tên hàng theo §6 dòng 119).
  2. `BanHang` (`ffill` theo `HĐ` trên từng sheet trước khi gộp 18 sheet tháng; khử dòng trùng trong cùng `HĐ`):
     - Phân loại `Loại dòng`: `'Hàng hóa'`, `'Voucher'`, `'Dùng điểm'`, `'Phí ship'`.
     - `Là mặt hàng` (`1` nếu `Loại dòng == 'Hàng hóa'`, `0` cho 3 loại còn lại).
     - `Tiền giảm hoặc phí dương` (`ABS(Thành tiền)` cho các dòng Voucher/Dùng điểm/Phí ship để trả số dương theo §6 dòng 118).
     - `Thành tiền dòng hàng` (bằng `Thành tiền` nếu `Loại dòng == 'Hàng hóa'`, bằng `0` cho các dòng Voucher/Điểm/Ship theo §1 dòng 16).
     - Đối chiếu `Tên hàng` qua cả `Tên chuẩn` và `Tên gọi khác` của `DanhMuc` để điền: `Mã SP`, `Tên chuẩn`, `Nhóm`, `Hãng`, `Số / Size`, `Hệ số quy đổi`, `Số lượng quy đổi`, `Đơn vị cơ bản`.
     - Đầy đủ `Ngày chuẩn`, `Tháng chuẩn`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Là khách lẻ`, `Định danh khách`, `Được tính công nợ`, `Là dòng đầu đơn`.
  3. `KhachHang` (có `Ngày đăng ký chuẩn`, `Tháng đăng ký chuẩn` theo §6 dòng 120), `NhapHang` (có `Số lượng quy đổi`), `ThuChi`.

### 3.14. `dev_014` — Cửa hàng Điện thoại ([README.md](file:///d:/CODE%20PLAYGROUND/Projects/Competitions/Zalo-AI-Challenge-2026/DataMate/datasets/public_test/data/dev_014/README.md))

- **Gộp 15 sheet tháng của `SoBanHang`; chuẩn hóa thành 9 bảng nghiệp vụ và `DonHang_Chuan` theo §2.8:**
  1. `GhiTat` (PK: `Ghi tắt`): Bổ sung `Dòng máy`, `Hãng` theo §6 dòng 140.
  2. `SoBanHang` (`ffill` theo `STT` trên từng sheet trước khi gộp 15 sheet tháng; khử dòng trùng trong cùng `STT`):
     - Join sẵn `GhiTat`: `Tên hàng đầy đủ`, `Loại` (`'máy mới'`, `'máy cũ'`, `'phụ kiện'`), `Dòng máy`, `Hãng`.
     - Bổ sung: `Ngày chuẩn`, `Tháng chuẩn`, `Trạng thái chuẩn`, `Đơn hợp lệ`, `Là dòng đầu đơn`, `Là khách lẻ`, `Định danh khách`, `Khách phải trả đơn`, `Được tính công nợ`. `Tiền còn nợ đơn` tính tại `as_of_date` từ các sổ dưới đây, không điền một số dư cố định cho mọi ngày.
  3. `ThuMayCu`: Join nhiều-một với `DonHang_Chuan` theo khóa ánh xạ từ `Trừ vào (STT sổ bán)` để lấy ngày đặt, `Trạng thái chuẩn`, `Đơn hợp lệ`. Giữ nguyên số dòng và tổng `Giá thu` sau join; không join trực tiếp vào các dòng hàng của `SoBanHang` (§6 dòng 137).
  4. `SoNo` (một dòng/đơn nợ) và `TraNo` (một dòng/lần trả): Tách từ sheet `SoNo.xlsx` / `Sổ nợ`. Nguồn không có cột `STT`; trích tham chiếu `STT ...` từ `Ghi chú`, nhận diện đầu nhóm bằng thông tin đơn rồi fill thuộc tính đơn trong nhóm. `Nợ` là dư nợ sau trả lúc mua; mỗi cặp `Ngày trả`/`Đã trả`, kể cả trên dòng đầu, là một lần thanh toán. Không fill ngày hoặc số tiền thanh toán xuống dòng khác. Không tự tạo hạn trả vì nguồn không ghi. Tham chiếu đơn không xác định phải được báo cáo.
  5. `SoGop` (một dòng/hợp đồng) và `TraGop` (một dòng/lần góp): Tách từ sheet `SoNo.xlsx` / `Trả góp`, nhóm theo `STT`. `SoGop` giữ `Ngày`, `STT`, `Khách`, `SĐT`, `Máy`, `Giá`, `Trả trước`, `Số kỳ`, `Góp/tháng`, `Hạn góp (ngày)`; `TraGop` giữ từng `Ngày góp`/`Đã góp` kể cả dòng đầu. Chỉ fill thuộc tính hợp đồng trong nhóm, không fill thuộc tính từng lần góp.
  6. `LichGop` (một dòng/đơn/kỳ, khóa ghép `Khóa đơn` + `Số thứ tự kỳ`): Sinh đúng `Số kỳ` kỳ từ hợp đồng, không giả định có cột nguồn `Kỳ 1..Kỳ 6`. Kỳ đầu ở tháng ngay sau tháng mua, ngày đến hạn lấy từ `Hạn góp (ngày)`; các kỳ tiếp theo cộng tháng, clamp cuối tháng nếu ngày đó không tồn tại. Khi truy vấn, phân bổ tổng tiền đã góp đến `as_of_date` vào kỳ sớm nhất còn thiếu; tách `Trả trước` khỏi tiền góp. Kỳ quá hạn phải có hạn **nhỏ hơn** ngày hỏi và chưa góp đủ; giữ phần trả thiếu và phần trả vượt kỳ để phân bổ tiếp.
  7. `SoBaoHanh`: Từ sheet `SoNo.xlsx` / `Bảo hành`, mỗi dòng là một lượt độc lập; không fill cấp đơn và không khử các lượt giống nhau. Chuẩn hóa `Ngày nhận chuẩn`, `Quý nhận`; chuẩn hóa `Máy` theo dòng máy đã dẫn xuất từ `GhiTat` với ánh xạ duy nhất theo dòng máy/hãng, không join trực tiếp một dòng bảo hành vào nhiều biến thể dung lượng/màu. Giữ `IMEI` để truy vết, không làm mất các lượt quay lại của cùng máy.

---

## 4. Lộ Trình Thực Thi (Implementation Tasks)

Các đường dẫn bên dưới tính từ root repository `DataMate`.

- [ ] **Task 0 — Chốt manifest nguồn và hợp đồng schema:** Đọc trực tiếp file phát hành của cả 14 business, đối chiếu README/rulebook và lập mapping file/sheet/cột nguồn → bảng/cột chuẩn hóa. Khai báo mức chi tiết của mỗi bảng, khóa, kiểu, nullable, phép dẫn xuất, mốc hiệu lực, khả năng trả lời và các join nhiều-một. Kiểm chứng số bảng/sheet; tên bảng trong §3 là tên đích dự kiến, không là bằng chứng bảng nguồn tồn tại. Không dùng tên cột đã đổi dấu cách thành dấu gạch dưới của SQLite export để thay cho header nguồn mà không có mapping.
- [ ] **Task 1 — Normalizer và truy vết:** Xây dựng `src/data/schema_normalizer.py` với API `normalize_business_tables()` trả tables chuẩn hóa, manifest và báo cáo chất lượng. Xóa dòng tổng, xác định nhóm rồi fill trong nhóm, gán năm, khử trùng có điều kiện, gộp bảng và bổ sung cột chung/đặc thù. Tạo `DonHang_Chuan` khi cần; kiểm tra cardinality của mọi join. Giữ nguồn nguyên trạng và ghi số dòng bị loại/tách cùng lý do.
- [ ] **Task 2 — Tích hợp và rebuild cache:** Gọi normalizer đúng một lần trong `src/data/profiler.py`, sau ingestion và trước tạo digest/bundle; rà soát cleanup hiện có để tránh chuẩn hóa hai lần. Tạo lại `tables`, `combined_tables`, `schema_digest`, `columns_directory`, `table_keys`, `combined_keys` từ cùng kết quả, không xuất hiện đồng thời bản tháng và bản gộp của cùng thực thể. Đồng bộ đường SQLite mà sandbox được phép truy cập với bản chuẩn hóa.
  - Thêm `schema_version`, `normalizer_version`, fingerprint nội dung file nguồn + README + rulebook vào bundle/meta. Kiểm tra trước nhánh trả cache sớm của `compile_business_bundle()`; cache thiếu hoặc lệch version/fingerprint phải rebuild tự động, không phụ thuộc người dùng nhớ `force_rebuild`.
  - `src/data/data_store.py` chỉ nạp tables từ bundle; ghi version/fingerprint vào `__meta` của DuckDB và rebuild khi không khớp. Tạo bundle/meta/SQLite/DuckDB qua file tạm hoặc generation riêng, chỉ công bố bộ kết quả đã kiểm chứng; tránh trộn schema giữa các lần build. Giữ `force_rebuild` làm cơ chế chủ động.
- [ ] **Task 3 — Xuất và kiểm chứng 14 database:** Xuất `databases/refactored/dev_001.sqlite` .. `dev_014.sqlite` từ cùng bundle đã kiểm chứng, có PK/FK/index theo manifest. Kiểm tra tính duy nhất của PK, FK không mồ côi, số bảng/dòng, số lượng và tổng tiền sau các phép biến đổi. NULL hợp lệ được giữ theo §2.9; lỗi parse, quy đổi không khớp và join mơ hồ phải được báo cáo và xử lý trước nghiệm thu. Kiểm tra catalog, giá trị và kết quả truy vấn đại diện nhất quán giữa SQLite, bundle và DuckDB.
- [ ] **Task 4 — Tích hợp query và thời gian:** Cập nhật `src/data/query_tools.py`, `src/domain/period_tools.py` và helper parse ngày liên quan trong `src/data/dm_helpers.py` để ưu tiên cột chuẩn hóa, hỗ trợ ngày nguồn `DD/MM/YYYY`, năm từ sheet và số serial Excel khi có. Không âm thầm sửa ngày nguồn sai như `2026-02-29`; chỉ clamp khi sinh kỳ lịch/so kỳ hoặc lịch góp theo quy tắc. Áp dụng bộ lọc khách rõ ràng cho thống kê khách; tổng shop vẫn tính khách lẻ. Tính nợ, lịch góp và số dư có đủ nguồn tại `as_of_date`; trả `unanswerable` khi thiếu thông tin cần thiết. Rà soát prep `ffill`/dedupe/quy đổi ở tầng query để không làm lại trên dữ liệu đã chuẩn hóa.
- [ ] **Task 5 — Kiểm thử hồi quy và nghiệm thu:** Thực hiện các ca ở §5, chạy test liên quan của profiler/store/query/period và đối chiếu câu hỏi đại diện của mỗi business trước/sau refactor. Mọi chênh lệch phải được giải thích bằng dữ liệu nguồn và rulebook; số bảng/dòng đúng chưa đủ chứng minh đáp án đúng.

## 5. Tiêu Chí Nghiệm Thu & Ca Hồi Quy Bắt Buộc

1. **Fill đúng ranh giới:** Đơn A có bớt/thu máy cũ/ghi chú trả hàng; đơn B cùng sheet để trống các ô này. B không kế thừa A, trong khi dòng tiếp tục của A nhận đúng thuộc tính. Dòng đầu file/sheet mới không nhận dữ liệu file/sheet trước. Bảng sự kiện độc lập không bị fill hoặc dedupe mặc định.
2. **Khách `dev_005`:** Các tên khách thật tạo định danh ổn định dù không có mã khách; biến thể hoa/thường/khoảng trắng về cùng khách. Khách lẻ bị loại khỏi xếp hạng nhưng vẫn có trong tổng doanh thu/nợ nếu đủ điều kiện. SQL `GROUP BY` và query tool đều không trả nhóm NULL trong bảng theo khách.
3. **Thiếu giá nhập `dev_005`:** Pipeline vẫn build được danh mục và thông tin lô từ `DonNhapHang`/`DonNhapHang_ChiTiet`. Không yêu cầu `PhieuNhapKho`, `KiemKeKho`, `Mã khách`; câu hỏi tiền vốn lô phải là `unanswerable`, không là 0. NULL thiếu nguồn được phân biệt với lỗi parse/join.
4. **Join không nhân tiền:** Đơn có hai dòng hàng và một lần thu tiền/thu máy cũ vẫn chỉ có một sự kiện thu sau join. Thử cả nhiều lần thu của cùng đơn. Tổng tiền và số dòng sự kiện không đổi; khóa đơn trùng hoặc tham chiếu mơ hồ làm kiểm chứng thất bại, không bị che bằng `drop_duplicates` sau join.
5. **Nợ và góp `dev_014`:** Trích đúng `STT` từ ghi chú sổ nợ; giữ lần trả ở dòng đầu và các dòng tiếp tục, không fill tiền/ngày trả. Sinh đúng số kỳ từ `Số kỳ`, xử lý đổi năm/cuối tháng, trả thiếu, trả trước hạn, một lần trả cho nhiều kỳ. Kỳ đến hạn đúng ngày hỏi chưa quá hạn; khoản trả sau ngày hỏi không giảm dư nợ tại ngày hỏi. Nợ thường và góp cùng được tính theo rulebook, mỗi đơn chỉ tính một lần.
6. **Cache migration:** Bắt đầu bằng bundle/meta/DuckDB cũ có `columns_directory`; chạy không có `force_rebuild` vẫn nhận schema mới. Thay version normalizer hoặc nội dung nguồn/README/rulebook phải rebuild đủ artifacts; chạy lại khi không đổi thì dùng cache. Build lỗi không công bố một bộ artifacts có version trộn lẫn.
7. **Bảo toàn nghiệp vụ:** Dòng trùng trong cùng đơn được loại một lần; hai đơn khác nhau và các lượt sửa xe độc lập giống nhau vẫn được giữ. Tách topping bảo toàn tiền dòng gốc; quy đổi không nhân hai lần. Phiếu trả sau `as_of_date` vẫn loại cả đơn khỏi doanh thu theo ngoại lệ trạng thái, nhưng khoản trả nợ sau ngày hỏi chưa được tính.
8. **NULL, khóa và dữ liệu theo ngày:** Cho phép định danh khách lẻ, size/biển số không ghi và giá nhập không phát hành là NULL theo manifest; khóa bắt buộc không được NULL. Snapshot tồn/nợ cuối dữ liệu không được dùng cho ngày khác khi thiếu lịch sử. Kiểm chứng số dư trên ít nhất hai `as_of_date` ở business có đủ sự kiện; mốc không đủ dữ liệu phải trả `unanswerable`.
9. **Đối chiếu toàn pipeline:** Đủ 14 database, không còn bảng tháng lẻ trong catalog chuẩn hóa; mẫu truy vấn tiền/số lượng/số đơn cho kết quả nhất quán ở SQLite và DuckDB. Lưu báo cáo số dòng trước/sau, tổng tiền đối chiếu, số NULL theo lý do, lỗi tham chiếu và kết quả các ca hồi quy cùng version/fingerprint của bản build.


## Xuất SQLite

Chạy từ thư mục DataMate:

```powershell
python -m scripts.export.export_refactored_sqlite
```

Tùy chọn `--business dev_005 dev_014` xuất lại một nhóm business và `--rebuild` tạo lại cache. Manifest nội bộ lưu phiên bản, cột nguồn, số dòng, số NULL và các tham chiếu đơn chưa khớp. File SQLite xuất chỉ chứa bảng nghiệp vụ. Dùng `DonHang_Chuan` khi tính chỉ tiêu ở cấp đơn hoặc liên kết sự kiện thanh toán.

Lệnh xuất đầy đủ cũng tạo `databases/refactored/public_test_all.sqlite`. Chạy `python -m scripts.export.export_refactored_sqlite --combined-only` để gộp lại 14 file hiện có. Trong file tổng, tên bảng có tiền tố business, ví dụ `dev_005_BanHang` và `dev_014_SoBanHang`.

Schema công khai dùng một tên cho mỗi cột truy vết, gồm `Nguồn file`, `Nguồn sheet`, `Dòng nguồn` và `Năm nguồn` khi có. Hai cột nghiệp vụ cùng nghĩa chỉ được gộp khi giá trị và vị trí NULL khớp trên toàn bảng. Manifest ghi tên cũ và tên còn lại trong `column_aliases` của từng bảng.

Sau chuẩn hóa, các cột toàn NULL trong bảng có dữ liệu được bỏ khỏi schema công khai và ghi vào `empty_columns` trong manifest. Cột có ít nhất một giá trị, kể cả 0, vẫn được giữ. Khóa và schema của bảng chưa có dòng vẫn được giữ để bảo toàn cấu trúc.

Các cột tiền được xác định theo tên và ngữ cảnh của bảng. SQLite lưu số tiền theo đồng bằng `INTEGER` nếu mọi giá trị là số nguyên, hoặc `REAL` nếu có phần lẻ. Bộ đọc hiểu các cách ghi như `45,000`, `45.000đ`, `45 000`, `45k`, `1,5tr` và `1tr5`. Manifest ghi `money_columns` và số lần xuất hiện của giá trị không đọc được trong `invalid_money`. Ô trống và giá trị không đọc được lưu `NULL`.

Tên cột công khai trong SQLite dùng `snake_case` không dấu. Các nhãn cùng nghĩa dùng chung tên. Ví dụ, `Addr` và `DiaChiLienHe` dùng `dia_chi`, `Phone` và `SĐT` dùng `so_dien_thoai`, còn `Phí ship` và `PhiVanChuyen` dùng `phi_van_chuyen`. DataFrame nội bộ giữ tên đang dùng và công cụ truy vấn chấp nhận cả tên SQL để tương thích.

Trong các bảng đơn hàng đã chuẩn hóa, `id_don_hang` là khóa liên kết tới `DonHang_Chuan`, với một dòng cho mỗi đơn ở bảng này. `ten_khach_hang` lưu tên chuẩn và là NULL với khách lẻ. Các shop dùng mã khách giữ thêm `ma_khach_hang` để phân biệt khách trùng tên. `trang_thai_don_hang` dùng bốn giá trị theo rulebook là hoàn thành, huỷ, trả hàng và đang giao. Nhãn trong cột trạng thái gốc được giữ ở `trang_thai_don_hang_nguon` khi có.

Bảng `column_mapping` trong `databases/refactored/public_test_all.sqlite` ánh xạ tên SQL về tiêu đề nguyên văn đã xác minh. Tra theo `table_name` và `sql_column`. Mỗi vị trí tiêu đề nguồn có một dòng. `source_file` là đường dẫn tương đối từ `datasets/public_test/data`; `source_sheet`, `header_row` và `header_column` xác định vị trí trong Excel. Cột tự sinh hoặc chưa xác minh được tiêu đề trực tiếp có `source_header` là NULL. Chạy `python -m scripts.export.export_public_test_column_mapping` để tạo lại bảng này sau khi xuất file tổng.

Kiểm kê thực tế ghi nhận `dev_004` có sổ hạn nợ và tồn kho, `dev_007` có mã khách, `dev_010` thiếu cột Số / Size trong danh mục, và `dev_013` có 14 sheet bán hàng cùng bảng khuyến mãi. Số liệu theo ngày dùng các sự kiện gốc và mốc hỏi. Với `dev_005`, giá nhập lô và ngày của từng lần trả hàng không có trong nguồn.
