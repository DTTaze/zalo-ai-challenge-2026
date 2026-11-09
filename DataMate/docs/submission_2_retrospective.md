# Submission 2 — ghi chép từ câu hỏi đầu vào đến đáp án đầu ra

Ngày ghi chép: 07/11/2026.

## 1. Kết quả và phạm vi

Người dùng báo điểm public test của submission 2 đã tăng lên **0,59**. Đây là kết quả do người dùng cung cấp, chưa có bảng chấm đúng/sai từng câu để đối chiếu.

Theo `docs/evaluation.md`, leaderboard dùng **Penalized Accuracy (PA)**:

```text
PA = (số câu đúng − số câu sai) / tổng số câu
đúng: +1; sai: −1; abstain hoặc thiếu câu: 0
```

Vì vậy, **0,59 PA không đồng nghĩa với độ chính xác 59%**. Một đáp án chỉ đúng khi cả `type` và giá trị khớp đáp án tham chiếu; không có điểm từng phần.

File đã tạo: `submissions/submission_2.jsonl`.

| Hạng mục kiểm tra cục bộ | Kết quả |
|---|---:|
| Tổng câu hỏi | 1.000 |
| Số business | 14 |
| ID duy nhất trong file nộp | 1.000 |
| Câu `abstain` | 0 |
| Câu `unanswerable` | 30 |
| Câu trả lời bằng các kiểu còn lại | 970 |

Phân bố kiểu đầu ra: 597 `number`, 189 `percent`, 64 `list`, 58 `string`, 40 `date`, 30 `unanswerable`, 11 `boolean`, 11 `table`.

**Kiểm tra hợp lệ không chứng minh đáp án đúng.** Các ví dụ dưới đây lấy từ file đã nộp để mô tả cách làm; chúng chưa được xác nhận riêng lẻ bằng đáp án chuẩn.

## 2. Cách thực hiện thực tế

Yêu cầu của lần này là để trợ lý đọc hiểu câu hỏi và điều phối việc tìm dữ liệu, không chạy lại pipeline có sẵn của người dùng. Cách làm thực tế là:

1. Đọc `datasets/public_test/rulebook.md`, câu hỏi và README của từng business.
2. Trợ lý diễn giải từng câu, chọn nguồn dữ liệu, khoảng thời gian, phép tính và kiểu đáp án.
3. Viết các script hỗ trợ mới trong `.cache/manual_submission2_devNNN.py` để đọc dữ liệu và thực hiện phép tính chính xác.
4. Rà soát kết quả, sửa lỗi đọc dữ liệu hoặc gán câu hỏi, rồi ghép thành file nộp.

Các script này không import pipeline `src/` của người dùng. Tuy nhiên, đây cũng **chưa phải một agent tổng quát tự giải câu hỏi mới**: nhiều câu được ánh xạ thủ công từ ID sang phép tính. Phần suy luận chọn phép tính do trợ lý làm; phần cộng, lọc, nối bảng và xuất JSONL do code mới thực hiện.

Submission cũ được dùng để phát hiện các chênh lệch cần kiểm tra. Không coi kết quả cũ là đáp án chuẩn và không sao chép nó để thay cho việc tính lại từ dữ liệu.

## 3. Luồng xử lý từ input đến output

```text
Một dòng questions.jsonl
    │ id + business_id + question + as_of_date
    ▼
Hiểu câu hỏi
    │ chỉ số nào? đối tượng nào? kỳ nào? so sánh/ranking ra sao?
    ▼
Đọc rulebook và README của business
    │ định nghĩa chỉ số + ý nghĩa cột + quy tắc riêng của ngành
    ▼
Tìm bảng/file/cột cần thiết
    │ hóa đơn, dòng hàng, khách, thanh toán, nhập, kho, lô, giá, chi phí
    ▼
Chuẩn hóa và nối dữ liệu
    │ ngày, tiền, mã, tên, đơn vị, dòng trống kế thừa, dòng trùng
    ▼
Lọc đúng tập giao dịch và đúng thời điểm
    │ doanh thu khác công nợ; ngày đặt khác ngày trả tiền
    ▼
Tính chỉ số / xếp hạng / kiểm tra khả năng trả lời
    ▼
Chọn type và tạo answer hoặc reason
    ▼
Ghép theo ID gốc → kiểm tra JSONL → submission_2.jsonl
```

### Bước 1 — Đọc câu hỏi thành yêu cầu tính toán

Input có bốn trường quan trọng:

```json
{"id":"q_01d1099489a0","business_id":"dev_005","question":"Từ đầu tháng này tới hết hnay, dthu cao hay thấp hơn cùng kỳ tháng trước mấy %?","as_of_date":"2025-03-18"}
```

Diễn giải thành kế hoạch:

```text
business: dev_005
chỉ số: doanh thu
kỳ hỏi: 01/03/2025–18/03/2025
kỳ so: 01/02/2025–18/02/2025
phép tính: (doanh thu kỳ hỏi / doanh thu kỳ so − 1) × 100
làm tròn: 2 chữ số thập phân
type: percent
```

Khó khăn là câu có viết tắt, không dấu, lỗi gõ và từ địa phương: `dthu`, `hnay`, `bnhiu`, `th3`, `tháng ni`, `tuần rồi`. Chuẩn hóa câu giúp nhận ra ý định, nhưng vẫn phải giữ nguyên tên hàng, mốc ngày và điều kiện trong câu gốc.

### Bước 2 — Chọn nguồn theo business, không dùng một schema chung

| Business tiêu biểu | Dạng dữ liệu | Cách tìm thông tin |
|---|---|---|
| dev_003 | Excel bán hàng tách năm, phiếu thu, sổ nhập, chi phí | Nối mã đơn và mã hàng; tính lãi từ dòng bán, nợ từ tổng đơn và phiếu thu |
| dev_004 | Sổ Excel theo sheet tháng | Đọc từng sheet, kế thừa mã đơn, nhận dòng trả âm, nối sổ giao và hạn nợ |
| dev_005 | 17 file bán hàng theo tháng và bảng thuốc/lô/quy đổi | Ghép tháng, chuẩn hóa tên, nối SKU, quy đổi đơn vị, loại đơn trả |
| dev_006 | SQLite POS | Đọc bảng đơn, chi tiết, thanh toán, thẻ kho, lô và thông tin thuốc |
| dev_008 | Hai file chi tiết hóa đơn lớn | Ghép file, bỏ dòng xuất trùng, nhóm theo Bill, nối danh mục hàng |

README giải thích quan hệ giữa các file và ý nghĩa từng cột. Ví dụ, cột giá vốn trên dòng bán có thể là giá vốn **một đơn vị bán**, trong khi số lượng cơ bản đã được quy đổi ở cột khác. Chọn nhầm hai cột này làm sai lãi gộp dù tổng doanh thu vẫn đúng.

### Bước 3 — Chuẩn hóa dữ liệu trước khi tính

| Khó khăn gặp thực tế | Cách xử lý trong submission 2 | Điều cần bảo toàn |
|---|---|---|
| Ngày có dạng `01/03/2025`, `1 thg 3 2025`, serial Excel `45717`, timestamp ISO | Viết bộ đọc theo dạng dữ liệu; chuyển serial theo mốc Excel; lấy ngày chuẩn và giữ giờ khi cần | Không đảo ngày/tháng, không bỏ giao dịch trong ngày cuối |
| Tiền có dạng `84,000`, `7.000đ`, `1386k`, `11,067tr`, `1tr120` | Bộ phân tích tiền riêng cho các nguồn có quy ước này | Dấu phẩy trong số triệu có thể là dấu thập phân; không xóa mọi dấu một cách máy móc |
| Các dòng tiếp theo của đơn để trống khách/trạng thái/mã đơn | Kế thừa thông tin trong nhóm đơn | Ô trống kế thừa không phải khách lẻ hay đơn hoàn thành |
| Dòng giống hệt nhau do lỗi xuất | Bỏ bản sao của dòng thuộc cùng đơn | Không xóa hai giao dịch khác nhau chỉ vì cùng hàng và số tiền |
| Tên có dấu/không dấu, khác hoa/thường | Chuẩn hóa để tìm khớp; ưu tiên mã nếu có | Hai mã khách trùng tên vẫn là hai khách |
| Tên gọi cùng một mặt hàng | Ánh xạ có đối chiếu danh mục, như `Mực rán nước mắm` → `Mực chiên nước mắm`, `cá tràu` → `cá lóc` | Không dùng ghép gần đúng để tự tạo nhóm hàng không có trong dữ liệu |
| Khách lẻ ghi bằng `khách lẻ`, `lẻ`, `kl` | Loại các nhãn này khỏi thống kê số khách và ranking khách | Doanh thu của đơn khách lẻ vẫn thuộc doanh thu toàn shop |

Ở dev_003, thao tác đọc dữ liệu phát hiện 1.994 dòng trùng hoàn toàn. Việc bỏ các bản sao này là một nguyên nhân khiến kết quả tính lại khác submission cũ. Chênh lệch với file cũ chỉ là dấu hiệu để kiểm tra, không tự chứng minh bên nào đúng.

### Bước 4 — Chọn đúng giao dịch cho đúng chỉ số

Đây là phần dễ sai nhất vì một đơn có thể được tính trong báo cáo này nhưng bị loại trong báo cáo khác.

| Chỉ số | Quy tắc áp dụng |
|---|---|
| Doanh thu và số đơn bán | Loại đơn hủy và toàn bộ đơn có trả hàng, kể cả trả một phần; đơn đang giao vẫn tính |
| Doanh thu đơn | Cộng thành tiền dòng hàng; không dùng tổng khách phải trả để thay thế |
| Doanh thu theo kỳ | Theo ngày đặt đơn, không theo ngày giao hoặc ngày thu tiền |
| Công nợ tại ngày D | Tổng phải trả cả đơn trừ các khoản đã trả đến hết D; loại đơn hủy và COD; đơn trả hàng còn nợ vẫn tính |
| Nợ thêm trong kỳ | Phần chưa trả ngay trong ngày mua của các đơn ghi nợ đặt trong kỳ |
| Trả nợ trong kỳ | Khoản trả sau ngày mua, có ngày trả trong kỳ, kể cả cho đơn kỳ trước |
| Lãi gộp | Thành tiền dòng bán trừ số lượng theo đơn vị bán × giá vốn một đơn vị bán |
| Lãi ròng tháng | Lãi gộp trừ mọi khoản trong sổ chi phí tháng đó |
| Tỷ lệ hủy | Số đơn hủy / mọi đơn đặt trong kỳ, gồm cả đơn trả và đang giao |
| Bán chạy | Tổng số lượng theo đơn vị cơ bản; không phải doanh thu hay số dòng |

Không thể dùng một bảng đã lọc đơn trả cho tất cả phép tính: làm vậy sẽ mất các khoản nợ còn lại của đơn trả hàng hoặc các đợt giao đã thực hiện.

### Bước 5 — Giải quyết thời gian tương đối

`as_of_date` là “hôm nay” của từng câu; không dùng ngày chạy máy hoặc ngày cuối dữ liệu thay thế.

- Tuần bắt đầu thứ Hai; tuần trước là cả thứ Hai–Chủ nhật liền trước.
- N ngày gần nhất có tính hôm nay.
- Tháng này chỉ đến hết hôm nay; so tháng trước dùng cùng số ngày.
- Tháng/quý không ghi năm cần suy theo ngày tham chiếu và rulebook.
- Ca sáng 06:00–13:59; ca chiều 14:00–21:59.
- “Quá 7 ngày” dùng `tuổi nợ > 7`, không dùng `>= 7`.
- Tết tra `calendar.csv`: Tết 2026 trong phép tính này là 10/02/2026–26/02/2026, gồm cả hai đầu.

### Bước 6 — Tính và xuất đúng kiểu

Trợ lý chọn phép tính cho từng ID; script thực hiện phép tính trên dữ liệu đã chuẩn hóa. Sau đó chọn `number`, `percent`, `string`, `date`, `boolean`, `list`, `table` hoặc `unanswerable`.

Các điểm phải kiểm tra riêng: phần trăm giảm có dấu âm; số tiền bình quân làm tròn nửa đồng lên; tháng dùng dạng `YYYY-MM`; ngày dùng `YYYY-MM-DD`; bảng cần có `columns` và `rows`; thứ tự các phần tử phải theo đúng yêu cầu câu hỏi.

## 4. Ví dụ đi trọn từ input đến output đã nộp

### 4.1. Câu viết tắt và so cùng kỳ tháng trước

**Input:** `q_01d1099489a0`, dev_005, ngày tham chiếu 18/03/2025.

> Từ đầu tháng này tới hết hnay, dthu cao hay thấp hơn cùng kỳ tháng trước mấy %?

**Tìm dữ liệu:** các file bán hàng tháng 02 và 03/2025; thông tin trả hàng trong bảng lô để xác định đơn phải loại.

**Xử lý:** khôi phục thông tin đơn từ dòng đầu; loại hủy/trả; cộng `Tổng tiền` dòng bán cho 01–18/03 và 01–18/02; áp dụng công thức phần trăm thay đổi.

**Output đã nộp:**

```json
{"id":"q_01d1099489a0","type":"percent","answer":-2.94}
```

Khó khăn được giải quyết: “tháng trước” ở đây không phải toàn bộ tháng 2, và “hôm nay” không phải ngày chạy chương trình.

### 4.2. Hiệu ứng tăng giá và quy đổi hộp → vỉ → viên

**Input:** `q_18d3b12b578f`, dev_005.

> Tiffy Dey hộp 25 vỉ x 4 viên lên giá 1.200đ từ ngày 02/06/2025; so 14 ngày kể từ ngày tăng giá với 14 ngày ngay trước, lượng bán tính theo viên tăng hay giảm bao nhiêu phần trăm?

**Tìm dữ liệu:** file bán tháng 5 và 6/2025, `DanhSachQuyDoi.xlsx`, danh mục sản phẩm và dữ liệu đơn trả.

**Xử lý:** so 02–15/06 với 19/05–01/06; quy mọi dòng Tiffy về viên theo chuỗi quy đổi; loại hủy/trả ở cả hai kỳ; tính `(lượng sau / lượng trước − 1) × 100`.

**Output đã nộp:**

```json
{"id":"q_18d3b12b578f","type":"percent","answer":-33.51}
```

Khó khăn được giải quyết: một hộp không phải một viên; không cộng số dòng bán hoặc chỉ lấy lượng theo đơn vị ghi trên dòng.

### 4.3. Câu hỏi theo lịch âm

**Input:** `q_1c0ec38b3d82`, dev_003.

> Dịp Tết 2026 quán có doanh thu bao nhiêu thế?

**Tìm dữ liệu:** `calendar.csv` và sheet bán hàng năm 2026.

**Xử lý:** tra 23 tháng Chạp năm trước và mùng 10 tháng Giêng; xác định kỳ 10–26/02/2026; cộng doanh thu dòng hàng của đơn hợp lệ trong kỳ.

**Output đã nộp:**

```json
{"id":"q_1c0ec38b3d82","type":"number","answer":84059600}
```

Khó khăn được giải quyết: không tự chọn kỳ nghỉ Tết phổ biến hoặc chỉ tính các ngày đầu năm âm lịch.

### 4.4. Nợ thêm khác tiền trả nợ

**Input:** `q_7470c487f115`, dev_003.

> Khách Lưu Sơn Hằng tháng 10 năm 2025 nợ thêm bnhiu, trả đc bnhiu? Cho số nợ thêm trước rồi số trả được.

**Tìm dữ liệu:** mã khách từ tên, các đơn ghi nợ, `BanHang_PhieuThu.xlsx`.

**Xử lý:** nợ thêm lấy tổng phải trả của đơn đặt trong tháng trừ tiền trả ngay ngày mua; trả nợ lấy các khoản thu trong tháng nhưng sau ngày mua. Hai tập không nhất thiết thuộc cùng các đơn hàng. Giữ thứ tự “nợ thêm, trả được”.

**Output đã nộp:**

```json
{"id":"q_7470c487f115","type":"list","answer":[14000,31000]}
```

### 4.5. Công nợ nằm trong ghi chú văn bản

**Input:** `q_67412073e116`, dev_008.

> Tính đến hết ngày 22/07/2026, 5 khách nào đang nợ nhiều nhất, mỗi người còn nợ bao nhiêu?

**Tìm dữ liệu:** hóa đơn, hình thức thanh toán `debt`, mã người mua, tổng đơn và cột `Note`.

**Khó khăn:** ghi chú không theo một mẫu duy nhất. Ví dụ:

| Ghi chú thực tế | Cách diễn giải |
|---|---|
| `nợ, đã trả đủ` | Nợ còn lại bằng 0 |
| `khách đưa trước 366k, còn thiếu 853 nghìn` | Nợ còn lại 853.000 |
| `ck 913 nghìn, thiếu lại 456.500đ` | Nợ còn lại 456.500 |
| `đưa trước 236k, còn lại ghi sổ` | Tổng đơn trừ 236.000 |
| `nợ cả đơn` | Nợ bằng tổng phải trả |

**Xử lý:** nhận diện mẫu ghi chú, chuẩn hóa tiền; gom nợ dương theo mã khách; xếp giảm dần; xuất bảng tên và số nợ. Các cách diễn giải này được dùng cho câu hỏi tại ngày cuối của dữ liệu dev_008; không suy ra lịch sử trả nợ ở ngày khác nếu ghi chú không cung cấp ngày trả.

**Output đã nộp:**

```json
{"id":"q_67412073e116","type":"table","answer":{"columns":["khach_hang","so_tien_no"],"rows":[["Tăng Đạt Phương - 0979 277 073",853000],["Lý Tâm Khánh",725000],["Hứa Châu Hùng",456500],["Bùi Tâm Mai",449500],["Vương Nhung Trung (0702059347)",443000]]}}
```

### 4.6. Lỗi cuối ngày làm tồn kho bằng sai giá trị

**Input:** `q_4d20e306e0bc`, dev_006, `as_of_date = 2026-06-07`.

> Cuoi ngay hom nay co may mat hang dang chay hang?

**Tìm dữ liệu:** `the_kho.NgayGioPhatSinh`, `TonCuoi`, mã hàng và loại hàng trong `san_pham`.

**Lỗi phát hiện:** so timestamp với `2026-06-07 00:00:00` đã bỏ mọi biến động phát sinh trong ngày 07/06, dẫn đến đáp án ban đầu bằng 0.

**Cách sửa:** lọc theo ngày đã chuẩn hóa để lấy trọn ngày; vẫn giữ timestamp gốc và mã giao dịch để xác định dòng cuối của từng hàng. Lấy `TonCuoi` ở dòng cuối và đếm hàng mua về để bán có tồn bằng 0.

**Output sau sửa đã nộp:**

```json
{"id":"q_4d20e306e0bc","type":"number","answer":1}
```

### 4.7. Thiếu thông tin phải trả `unanswerable`

**Input:** `q_e2e4e0639619`, dev_007.

> Trong tháng 11/2025, sản phẩm nào ngon nhất?

**Kiểm tra dữ liệu:** có giao dịch bán hàng nhưng không có đánh giá độ ngon. Doanh thu cao hoặc lượng bán lớn không phải tiêu chí được rulebook cho phép thay thế.

**Output đã nộp:**

```json
{"id":"q_e2e4e0639619","type":"unanswerable","reason":"Dữ liệu không ghi mức độ ngon của sản phẩm."}
```

Một trường hợp khác là câu hỏi nhóm sơn/điện ở dev_004. Dữ liệu không có cột nhóm hàng; cách phân nhóm bằng từ khóa tên sản phẩm từng tạo kết quả vô lý, như đưa bồn nước mang thương hiệu Sơn Hà vào nhóm sơn. Lượt rà soát cuối đã bỏ cách suy diễn này và đánh dấu ba câu liên quan là `unanswerable`.

## 5. Khó khăn khi điều phối và các lỗi đã sửa

### Dữ liệu lớn làm vòng lặp kiểm tra chậm

Các file Excel hóa đơn lớn mất nhiều thời gian đọc. Nếu mỗi thay đổi phép tính lại đọc toàn bộ workbook, thời gian chờ tăng mạnh và khó kiểm tra nhiều giả thuyết.

Cách xử lý: đọc dữ liệu thô một lần rồi lưu cache pickle cho dev_003, dev_005 và dev_008. Những lần sau thay đổi logic có thể dùng dữ liệu đã đọc. Cache chỉ giảm chi phí I/O, không xác nhận tính đúng; khi thay nguồn hoặc cách đọc cần tạo lại cache.

### Gán nhầm ID dù phép tính riêng lẻ đúng

Hai câu dev_007 đã bị đảo ánh xạ trong quá trình làm thủ công:

- `q_e2e4e0639619`: hỏi sản phẩm ngon nhất, phải là `unanswerable`.
- `q_e2f1ef732951`: hỏi doanh thu bình quân tháng 8/2026, output đã sửa là `number: 523525`.

Cách phát hiện: đối chiếu lại bộ ba **ID — nội dung câu — kiểu/giá trị đầu ra**, thay vì chỉ kiểm tra số lượng dòng. Đây là lỗi mà kiểm tra JSONL hợp lệ không bắt được.

### Chênh lệch với submission cũ khó phân biệt đúng/sai

Một số chênh lệch đến từ quy đổi đơn vị, bỏ bản sao dòng, loại cả đơn trả hàng, tổng dòng hàng khác tổng phải trả, hoặc dùng đúng ngày tham chiếu. Có chênh lệch lại do lỗi của script mới, như ranh giới cuối ngày ở thẻ kho.

Cách xử lý: quay lại định nghĩa trong rulebook, xem dòng dữ liệu liên quan và tính lại. Không chọn kết quả chỉ vì nó giống file cũ hoặc có vẻ hợp lý hơn.

### Tên, mã và kiểu đầu ra dễ trở thành nguồn sai số

Một khách có nhiều cách viết tên; cùng câu hỏi “khách nào” có thể được xuất bằng tên hoặc mã. Với câu hỏi nhiều chỉ số, `list` và `table` đều có thể truyền tải nội dung nhưng **bộ chấm yêu cầu đúng type**.

Trong submission 2 đã chuẩn hóa nhiều trường hợp và sửa tháng `YYYY-MM` sang type `date`. Tuy nhiên, tính nhất quán giữa tên/mã, tên cột bảng và lựa chọn `list`/`table` vẫn là rủi ro cần rà soát thêm; chưa có phản hồi từng câu để xác nhận đây là nguyên nhân mất điểm cụ thể.

## 6. Ghép file và kiểm tra trước khi nộp

Script `.cache/merge_submission2.py` đọc 14 file kết quả riêng, ghép theo thứ tự ID trong `questions.jsonl` và kiểm tra:

1. Có đúng tập 1.000 ID, không thiếu, dư hoặc trùng.
2. Mỗi dòng đọc được dưới dạng JSON; dùng kiểu đáp án được hỗ trợ.
3. `number`/`percent` là số hữu hạn; `boolean` là boolean; `list` là mảng; `table` có `columns` và `rows`.
4. `unanswerable` có `reason` là chuỗi.

Kết quả cuối là 1.000 dòng hợp lệ, 1.000 ID duy nhất và không có `abstain`.

Những kiểm tra này chỉ bắt lỗi đóng gói và một phần lỗi kiểu dữ liệu. Chúng không phát hiện hết việc chọn sai kỳ, hiểu sai metric, nối nhầm đối tượng hoặc chọn type khác đáp án tham chiếu.

## 7. Điều còn hạn chế sau điểm 0,59

Điểm tăng cho thấy hướng đọc hiểu rồi tính lại từ dữ liệu có giá trị, nhưng **chưa đủ bằng chứng để kết luận bước nào tạo ra phần tăng điểm**. Chưa có đáp án chuẩn hoặc báo cáo lỗi từng câu, nên không gán nguyên nhân mất điểm cho một nhóm câu như một sự thật đã xác nhận.

Các hạn chế quan sát được từ cách triển khai:

- Ánh xạ thủ công theo ID khó mở rộng và có nguy cơ đảo câu; đã có một lỗi thực tế như vậy.
- Bộ chuẩn hóa tiền, ngày và tên viết riêng theo nguồn có thể còn mẫu chưa được bao phủ.
- Một số câu có rủi ro về tên/mã đối tượng, kiểu `list`/`table` và định dạng bảng.
- Không có `abstain` nghĩa là mọi câu chưa chắc chắn đều chịu khả năng bị trừ điểm. `unanswerable` là một đáp án về việc thiếu dữ liệu, không phải cơ chế bỏ qua câu chưa giải được.
- Không nên dùng mức tăng điểm để coi 970 câu có giá trị trả lời là đều đúng.
- Các script trợ giúp theo ID hiện tại chưa chứng minh khả năng giải câu hỏi hoặc business mới trong một lượt chạy tự động.

## 8. Cách cải thiện lượt tiếp theo theo cùng luồng input → output

| Chặng | Cải thiện đề xuất | Mục đích |
|---|---|---|
| Input câu hỏi | Tạo kế hoạch có cấu trúc gồm metric, kỳ hỏi, kỳ so, bộ lọc, đơn vị, ranking, output type | Kiểm tra ý nghĩa trước khi thực thi |
| Tìm nguồn | Ghi danh sách file/bảng/cột thực sự dùng cho từng câu | Truy ngược đáp án về bằng chứng |
| Chuẩn hóa | Lưu mẫu gốc và giá trị chuẩn hóa cho các giá trị bất thường | Phát hiện parser đọc sai tiền/ngày/tên |
| Chọn giao dịch | Tách điều kiện hợp lệ cho doanh thu, công nợ, giao hàng, tồn kho | Tránh tái sử dụng sai một bộ lọc |
| Tính toán | Lưu các tổng trung gian, số đơn bị loại và mẫu dòng góp vào kết quả | Kiểm tra số liệu không chỉ nhìn đáp án cuối |
| Xếp hạng | Giảm dần theo metric, hòa thì mã tăng dần theo tài liệu evaluation | Tránh thứ tự phụ thuộc cách group/sort |
| Output | Quy định thống nhất cách dùng mã/tên và schema từng dạng câu | Giảm lỗi đúng số nhưng sai type/nhãn |
| Rà soát | Hiển thị đồng thời ID, nguyên văn câu, kế hoạch và JSONL | Bắt lỗi đảo ID hoặc gán nhầm phép tính |
| Quyết định trả lời | Phân biệt thiếu dữ liệu, chưa giải được và đã đủ bằng chứng; cân nhắc `abstain` khi chưa đủ tin cậy | Phù hợp cơ chế phạt câu sai của PA |

Hồ sơ tối thiểu nên lưu cho mỗi câu ở lần sau:

```json
{
  "id": "question_id",
  "business_id": "dev_xxx",
  "question": "nguyên văn câu hỏi",
  "as_of_date": "YYYY-MM-DD",
  "plan": {
    "metric": "revenue_change_percent",
    "period": ["start", "end"],
    "baseline_period": ["start", "end"],
    "filters": [],
    "unit": "VND",
    "output_type": "percent"
  },
  "sources": ["file/bảng/cột"],
  "intermediate_values": {},
  "checks": [],
  "output": {"id": "question_id", "type": "percent", "answer": 0}
}
```

Đây là đề xuất lưu vết cho lượt sau; submission 2 hiện chưa có hồ sơ đầy đủ theo schema này cho cả 1.000 câu.

## 9. Tệp để đối chiếu

- Câu hỏi: `datasets/public_test/questions.jsonl`.
- Quy tắc nghiệp vụ: `datasets/public_test/rulebook.md`.
- Cách chấm: `docs/evaluation.md`.
- Dữ liệu gốc và README: `datasets/public_test/data/dev_001` đến `dev_014`.
- Script hỗ trợ mới: `.cache/manual_submission2_dev001.py` đến `.cache/manual_submission2_dev014.py`.
- Ghép và kiểm tra file: `.cache/merge_submission2.py`.
- Đáp án đã tạo: `submissions/submission_2.jsonl`.

Các script và file nộp nằm trong vùng có thể bị Git ignore của workspace; cần giữ hoặc sao lưu chúng nếu muốn tái hiện các ví dụ trong note.
