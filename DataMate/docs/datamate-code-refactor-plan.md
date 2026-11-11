# Kế hoạch hợp nhất refactor code và chuẩn hóa dữ liệu DataMate

Ngày khảo sát 10/11/2026. Trạng thái: đang triển khai kế hoạch hợp nhất refactor kiến trúc và chuẩn hóa bằng code. Bao gồm khảo sát train, kiểm tra code hiện tại và tham khảo năm repository ở commit cố định. Các chỉ tiêu chất lượng bên dưới là điều kiện nghiệm thu đề xuất, chưa phải kết quả benchmark.

Ưu tiên hiện tại: hoàn thiện code và test hồi quy để thành viên khác có thể dùng chung. Baseline PA, so sánh model và Docker offline chuyển sang đợt benchmark sau; các bước đó không chặn việc chia sẻ nhánh code. Trước khi chia sẻ, cần kiểm tra đường inference chung trên train/public, các entry point export, full suite và ghi rõ những phép biến đổi nghiệp vụ chưa được chuyển khỏi normalizer public cũ.

## Trạng thái triển khai

P0 runner đã có tùy chọn `--cohort heldout --limit N` để chạy validation nhỏ từ pilot đã khóa, trải câu qua các shop giữ riêng và lưu danh sách chọn trong từng run. Pilot hiện có 36 câu heldout trên 9 shop (24 heldout_family, 12 heldout_shop); chọn 12 câu phủ đủ 9 shop. Chưa chạy SLM vì endpoint offline chưa được bật; lượt benchmark đầu nên dùng 12 câu để phân loại lỗi model lập kế hoạch, tool, dữ liệu và định dạng, rồi mở lên 36/120 câu. Few-shot bán chạy nhất đã cập nhật sang `revenue_clean(mode="rank")` với lượng cơ bản thay cho ví dụ `rank` lọc một nhãn huỷ cố định.

P3 đã cho `revenue_clean(mode="rank")` quy đổi lượng bán theo bảng tra cứu có khóa sản phẩm + đơn vị qua `metric.unit_conversion`. Dòng có hệ số rõ được nhân đúng một lần; dòng dùng đơn vị cơ bản đã xác minh của sản phẩm dùng hệ số 1; sản phẩm vắng trong bảng chỉ được dùng hệ số 1 khi README nói rõ bảng chỉ liệt kê mặt hàng có đơn vị lớn. Thiếu hoặc mâu thuẫn quy tắc trả `unanswerable` với địa chỉ dòng nguồn. Hai ca hồi quy cho nhánh hợp lệ, thiếu README, đơn vị không có rule và hệ số mơ hồ đã qua. Smoke trên `biz_102` tháng 01/2025 xử lý 6.367 dòng hợp lệ: 366 dòng khớp rule, 5.960 dòng đơn vị cơ bản đã biết, 41 dòng dựa vào mô tả README. Đây chưa phải đối chiếu đáp án train.

P3 tiếp tục nhận diện `Quy ra ĐV lẻ` và `Quy ra đơn vị lẻ` là cột lượng đã quy đổi, theo README train `biz_101` và `biz_114`. `convert_units` cùng `revenue_clean` từ chối nhân hệ số thêm cho các cột này; ca hồi quy đã qua.

P3 đã cho `revenue_clean(mode="rank")` dùng thêm các phương trình quy đổi sản phẩm trong README qua `metric.unit_conversion.source="readme"`, cùng bộ kiểm tra dòng thiếu/mâu thuẫn của đường bảng tra cứu. Ca hồi quy có chuỗi thùng → lốc → hộp, dòng bán bằng hộp và sản phẩm không có rule. Trên train `biz_130`, lọc `Bia Tiger lon` cho 7.282 đơn vị cơ bản ở cả đường lượng thô + README và cột `Số lượng quy đổi` nguồn; đây là bất biến nguồn, chưa phải đáp án train.

P3 đã nối bộ quy đổi có kiểm chứng này vào `convert_units` qua `unit_conversion`, để truy vấn tổng số lượng dùng trực tiếp bảng quy đổi hoặc README. Tool chỉ cộng khi các dòng có cùng đơn vị cơ bản; ca hồi quy xác nhận tổng hợp lệ và `unanswerable` khi trộn hộp với chai. Đường gọi cũ bằng cột hệ số hoặc quy tắc README vẫn giữ hợp đồng.

P3 đã chuyển phép tách món + topping sang `src/data/toppings.py` dùng chung giữa bộ xuất public cũ và `rank`/`revenue_clean(mode="rank")` qua mapping `topping_split`. `revenue_clean` xếp hạng sau khi loại đơn huỷ/trả, chia tiền dòng cho món và topping theo giá ghi trong ô, giữ số phần topping và trả `unanswerable` kèm dòng nguồn khi mẫu ghi không parse được. Dữ liệu public `dev_002` có 84.146 dòng bán nguồn, mở thành 85.241 dòng gồm 1.095 topping; tháng 10/2025 khớp 5.325/5.325 dòng của bộ xuất public cũ theo dòng nguồn, tên mặt hàng, loại mục, số lượng và tiền. Smoke xếp hạng tháng này chạy được trên 3.226 đơn hợp lệ, đồng thời thử kết hợp `topping_split` và bảng quy đổi sản phẩm + đơn vị. Chưa đối chiếu đáp án câu hỏi.

P3 đã cho `join.left_on`/`join.right_on` nhận 1–3 cột theo thứ tự, kiểm tra số khóa hai bên bằng nhau, khóa lookup duy nhất và số dòng nguồn không đổi. Provenance tiền của cột lookup cũng dùng đủ các khóa để chỉ báo lỗi khi đúng tổ hợp nguồn được chọn. Ca hồi quy với cùng sản phẩm nhưng khác đơn vị xác nhận lookup đúng hệ số, loại khóa NULL và từ chối tổ hợp trùng/mơ hồ. Trên `biz_102` tháng 01/2025, join `Tên sản phẩm + Đơn vị tính` sang `DanhSachQuyDoi` giữ đủ 6.674 dòng và khớp 384 dòng; 6.290 dòng còn lại cần xác minh đơn vị cơ bản và quy tắc fallback trước khi tính số lượng bán chạy, không được mặc nhiên coi hệ số thiếu là 1.

P3 đã mở `revenue_clean(mode="rank")` cho `metric` số lượng (`number_kind="qty"`) để đáp ứng câu hỏi bán chạy nhất theo đơn vị cơ bản của rulebook, không mặc định xếp theo tiền. Tool dùng cùng tập đơn hợp lệ, loại `Phí phục vụ` khi `entity_type="item"` và báo `unanswerable` với dòng nguồn nếu số lượng của dòng đủ điều kiện thiếu/không parse được; lỗi nằm ở đơn huỷ không ảnh hưởng kết quả. Registry và prompt đã nêu rõ cách gọi này; ca hồi quy phân biệt top theo số lượng với top theo tiền và kiểm tra nguồn lỗi. Smoke query nguồn `biz_125/ban_hang.csv` cho top 3 `Bia Tiger lon` 5.616, `Bia Tiger Bạc lon` 4.388, `Bia Sài Gòn Special lon` 4.172 theo `Số lượng lẻ`; đây là kết quả chạy tool chưa đối chiếu đáp án train.

P3 đã thêm `revenue_clean(mode="rank")` để xếp hạng khách/mặt hàng/nhân viên trên tập đơn hợp lệ của cùng tool doanh thu: loại cả đơn huỷ và trả hàng (kể cả bảng trả ngoài), giữ đơn đang giao, báo `unanswerable` khi trạng thái chưa rõ. Kết quả dùng chung logic định danh `rank`, gồm loại khách thiếu mã trên shop có mã. Prompt/registry hướng agent đến mode này khi hỏi top theo doanh thu; `rank` chung tiếp tục phục vụ metric đã được người gọi lọc đúng. So sánh số không nhận mode xếp hạng. Ca hồi quy có đơn huỷ, trả xuyên bảng với cột mã đơn khác tên, đang giao và khách lẻ, kiểm tra cả code khách khai báo và alias trong manifest. `revenue_clean` còn nhận alias `trang_thai_don_hang` khi không truyền `status_col`, nên `Tình trạng đơn` của bảng nguồn được kiểm tra. Registry nay công bố `return_order_id_col` mà handler đã hỗ trợ.

P3 đã sửa `rank` cho quy tắc khách hàng có mã của train: khi `entity_type="customer"` và có `code_col` hoặc alias `ma_khach_hang` từ manifest, dòng thiếu mã là khách lẻ nên bị loại, kể cả tên khớp một khách có mã. Dòng có mã nhưng thiếu tên vẫn được tính và dùng mã làm nhãn hiển thị. Mặt hàng/nhân viên tiếp tục giữ dòng thiếu mã và chỉ nối theo tên khi có một mã ứng viên duy nhất. Ca hồi quy kiểm tra cả đường code khai báo tường minh và alias tự nhận từ common manifest. P2/P3 còn nhận diện `Mã khách mua` và `Mã khách lẻ/sỉ` là khóa khách, `Tình trạng đơn` là trạng thái đơn; profile nguồn `biz_129` cho quan hệ `don_hang` → `khach_hang` theo mã khách có match rate 1,0, ứng viên many-to-one (chưa tự join).

P3 đã đổi `convert_units` để các dòng sau filter có số lượng thiếu/không parse được hoặc hệ số thiếu/không dương trả `unanswerable` với số dòng và ví dụ file/sheet/dòng nguồn, thay vì ném lỗi kế hoạch không có bằng chứng. Khi filter bỏ dòng lỗi, phép quy đổi vẫn chạy trên tập hợp lệ. Ca hồi quy giữ nguyên dạng giá trị nguồn trong evidence và xác nhận cả hai đường. Tool còn từ chối nhân hệ số thêm với `Số lượng lẻ`, `SL lẻ`, `SL (ĐV cơ bản)` vì README train/public ghi các cột này đã ở đơn vị cơ bản.

P2/P3 đã nhận diện các header trạng thái chung `Trạng thái`, `Tình trạng`, `Xử lý`, `Status` là trạng thái đơn khi bảng có vai trò bán/đơn/hoá đơn; ở bảng khác manifest ghi `order_status_role_not_verified`. Header trùng vai trò tiếp tục được ghi conflict. Nguồn thực `biz_110/danh_sach_hoa_don.csv` xác nhận `Status` là trạng thái đơn; 15 dòng `Chờ giao` nay được xếp `đang giao` theo bốn trạng thái của rulebook, không còn nhãn chưa xác định trong profile. `dev_010/don_hang.csv` xác nhận alias `Xử lý`. Đã tăng phiên bản cache cả đường common và legacy vì classifier trạng thái dùng chung.

P2 đã mở rộng `ten_khach_hang` cho các header có nghĩa tên khách trong README train/public: `Khách hàng`, `Khách hàng (tên)`, `Tên KH`, `Khách`, `Bên mua`. Header `Đối tác` chỉ nhận vai trò tên khách ở bảng bán/đơn/hoá đơn; ở bảng khác được ghi `partner_role_not_verified` để không tự coi nhà cung cấp là khách. Khi nhiều cột cùng vai trò, manifest ghi conflict thay vì chọn tùy ý. Kiểm tra trực tiếp header nguồn `biz_101`, `biz_110`, `dev_009` cho đúng alias; `COMMON_VERSION` tăng để cache đường chung nhận mapping mới.

P4 đã thêm ca bất biến một file so với hai mảnh cùng họ, với ba cách ghi tiền `50k`, `100.000đ`, `100,000`/số không dấu phân cách. Compiler và `aggregate` cho cùng hai dòng số và tổng 150.000; `column_mapping` vẫn chỉ đúng các file nguồn của từng cách lưu.

P3 đã sửa `rank` khi có cột mã nhưng một số dòng thiếu mã ở thực thể mặt hàng/nhân viên: không bỏ các dòng có tên và metric; nếu tên chuẩn khớp duy nhất một mã đã thấy thì nối vào mã đó, còn tên chưa có mã giữ thành nhóm riêng. Tên khớp nhiều mã trả `unanswerable` với các mã ứng viên thay vì gán tùy ý. `code_col` được kiểm tra qua alias như các cột khác. Ca hồi quy xác nhận tổng top có cả dòng thiếu mã, không gộp hai tên khác dấu và báo mơ hồ khi cần. Khách hàng có mã áp dụng ngoại lệ theo rulebook ở ghi chú P3 phía trên.

P3 đã sửa `rank` dùng cùng khóa định danh giữ dấu với `aggregate` cho tên khách, mặt hàng và nhân viên khi không có mã thực thể. “Tống An” và “Tông An” không còn bị cộng chung; khác biệt hoa/thường, dấu câu được gom, còn tên không dấu chỉ nối với tên có dấu khi có đúng một ứng viên. Ca hồi quy kiểm tra thứ hạng và giá trị của cả bốn nhóm tên trên dữ liệu có va chạm dấu.

P3 đã áp dụng cảnh báo cột snapshot trong manifest theo từng phép truy vấn của `aggregate.variants`, `compare`, `ratio`, `balance` và `rank`. Trước đây chỉ `aggregate` đơn lẻ kiểm tra ngày snapshot, nên một biến thể hoặc xếp hạng có thể dùng số dư của ngày khác. Ca hồi quy tạo cột nợ chỉ có tại 24/06/2026 và xác nhận mọi đường trả `unanswerable` khi hỏi 25/06, đồng thời giữ phần kết quả hợp lệ của biến thể trước trong bằng chứng.

P3 đã nối kiểm tra `invalid_money_rows` sau filter vào `compare`, `ratio`, `balance` và `rank`. Trước đó các tool này gọi `_aggregate()` trực tiếp, có thể bỏ ô tiền parse lỗi khỏi kết quả; nay dòng lỗi còn tham gia phép tính trả `unanswerable` kèm địa chỉ nguồn. Với `rank`, kiểm tra thực hiện trên toàn bộ nhóm đủ điều kiện trước khi lấy top K, vì một ô tiền lỗi ở nhóm chưa vào top vẫn có thể đổi thứ hạng. Ca hồi quy xác nhận đường lỗi và đường filter loại lỗi.

P3 đã thêm đường `phone_debt_as_of` nhận mapping bảng/cột nguồn cho sổ hợp đồng, khoản trả và tùy chọn lịch góp, không chọn theo mã shop. Hợp đồng cùng mã được kiểm tra ngày mua và nợ ban đầu duy nhất; khoản trả sau ngày mua được tính đến mốc hỏi, các khoản thiếu mã/ngày/tiền hoặc trả vượt nợ báo `unanswerable`. Dữ liệu `dev_014` đi qua normalizer chung cho kết quả cộng hai sổ khớp bộ xuất public cũ tại 03/03/2026 (652.945.167 đồng, 106 đơn, 14 kỳ quá hạn, 31.700.000 đồng quá hạn) và 30/09/2026 (831.793.918 đồng, 143 đơn, 43 kỳ, 83.600.000 đồng). Đường public cũ vẫn hoạt động khi không có mapping; phép đối chiếu này chưa chứng minh các schema sổ nợ khác.

P2 đã đối chiếu 79.052 dòng nguồn `biz_125/ban_hang.csv` để đánh giá dấu phân cách tiền: 39.271 ô `Amount` và 39.552 ô `Giá 1 đv` có dạng một dấu phẩy trước ba chữ số, không có dạng dấu chấm ở hai cột này. Trong `Amount`, 39.234 ô dạng đó có cùng dãy chữ số ở một giá trị không dấu phân cách trong cột; với `Giá 1 đv` là 39.533 ô. Parser hiện tại cho 77.770 dòng khớp chính xác `Amount = Giá 1 đv × SL bán`; các dòng khác cần xét giảm giá và nghiệp vụ, nên không dùng tỷ lệ này để thay đổi parser chung. Bằng chứng ủng hộ cách đọc dấu phẩy là hàng nghìn cho hai cột của shop này, chưa giải quyết mọi chuỗi `1.000` ở schema khác.

P4 đã sửa điều kiện gộp các mảnh theo tháng/phần: so tập cột có dữ liệu nguồn thay vì thứ tự header, bỏ qua cột phụ rỗng hoàn toàn ở nguồn. Cột tiền có giá trị nguồn nhưng parse lỗi vẫn tham gia so schema để giữ provenance; một cột phụ có giá trị cũng giữ mảnh ở bảng riêng. Ca hồi quy đảo thứ tự cột CSV, đảo thứ tự sheet Excel và thêm cột rỗng xác nhận bảng `__ALL` và tổng truy vấn không đổi. `COMMON_VERSION` tăng để các cache đường chung được tạo lại theo điều kiện mới.

P3 đã sửa ví dụ few shot cho “giá nhập bình quân” theo rulebook train: `aggregate.weighted_avg` tính tổng (đơn giá × số lượng nhập) chia tổng số lượng nhập sau khi lọc phiếu huỷ. Ô giá hoặc số lượng thiếu và số lượng không dương trong tập được chọn trả `unanswerable` kèm số dòng lỗi và ví dụ nguồn; các ca hồi quy dùng số lượng không đều và phiếu huỷ để phân biệt với trung bình cộng đơn giá. Đây là sửa phép tính trong code chung, chưa phải kết quả benchmark đáp án.

P3 đã thêm đường `lot_inventory_as_of` nhận bảng và cột nguồn tường minh từ bundle chung, thay vì chỉ đòi bảng dẫn xuất `LoHang_ChiTiet`. Đường này dùng ngày nhập, ngày bán và ngày trả riêng; có thể chọn trạng thái đơn, SKU, hạn dùng và giá vốn. Ngày nhập/bán/trả và trạng thái có thể lấy từ bảng tham chiếu qua khóa được kiểm tra duy nhất, không nhân dòng. Dữ liệu thiếu ngày/số lượng cần thiết, chuyển động không khớp lô hoặc tồn âm được báo `unanswerable` theo phạm vi câu hỏi. Đường public cũ tiếp tục phục vụ các bundle đã xuất. Ca hồi quy dùng tên bảng/cột tùy ý và kiểm tra trước/sau trả hàng, thiếu ngày, lô không khớp, tồn âm và lookup ngày. Chạy trực tiếp trên năm bảng SQLite gốc của `biz_123` tại 28/06/2026 cho ra 160 lô, 5.734 đơn vị; đối chiếu `the_kho.TonCuoi` cuối ngày theo từng sản phẩm khớp 80/80 sản phẩm và tổng 5.734. Khi đối chiếu SQL cần dùng `don_hang.ThoiGianLap` dạng ISO vì `NgayLap` trộn định dạng, còn parser của tool đọc được cột ngày nguồn đó. Đây là bất biến nguồn, chưa thay thế đánh giá đáp án câu hỏi. Chưa tự suy ra mapping hoặc giá vốn lô khi nguồn không có bằng chứng.

P3 đã bỏ ngày trả hàng gán cứng `2026-05-10` khỏi đường tương thích public của `lot_inventory_as_of`. File `dev_005/DonHang_Lo.xlsx` có 363 dòng số trả dương nhưng chỉ ghi mã đơn, mã lô, số bán và số trả; không có ngày trả. Tồn tại mốc trước ngày đặt đơn vẫn xác định được, còn mốc sau đơn trả thiếu ngày trả `unanswerable` với mã lô bị ảnh hưởng. Test kiểm tra mốc trước đơn, sau đơn và sau ngày từng bị gán cứng. Đường chung nhận mapping tường minh như mô tả ở trên.

P3 đã đưa `customer_filter` của `debt_flow` qua cùng quy tắc định danh tên giữ dấu với bộ lọc chung. Tên `Tống An` không lấy nợ của `Tông An`; tên không dấu va chạm trả lỗi kế hoạch để agent dùng tên chính xác. Với bảng khách tra cứu, một tên ánh xạ tới nhiều mã khách cũng báo mơ hồ thay vì cộng các mã; thiếu `customer_col` khi có `customer_filter` được báo lỗi thay vì bỏ điều kiện. Ca hồi quy gồm tên trực tiếp, lookup trùng tên và thiếu cột khách; full suite đạt 175/175 ca (`python -m pytest -q`, 01:14).

P3 đã sửa `debt_flow` tính nợ phát sinh theo từng đơn: lấy phần tổng đơn chưa trả trong ngày mua, chặn âm ở từng đơn rồi mới cộng. Khoản trả dư của một đơn không còn bù sang đơn khác. Chế độ `repayment` chỉ cần ngày đơn và khoản trả sau ngày mua; tổng đơn mâu thuẫn hoặc không parse được, cũng như khoản trả cùng ngày lỗi, không chặn khoản trả nợ đã xác định. Ngược lại, `debt_added` bỏ lỗi ở khoản trả sau ngày mua vì chúng không ảnh hưởng nợ phát sinh. Việc kiểm tra trạng thái, nhãn thanh toán và tiền lỗi cũng giới hạn vào các đơn/dòng có thể tham gia từng chế độ. Ô tổng đơn hoặc tiền thu trống trong tập dòng đang tính trả `unanswerable` thay vì bị `sum()` bỏ qua. Ca hồi quy gồm trả dư, tổng đơn mâu thuẫn, tiền lỗi/trống và nhãn lạ ngoài phạm vi; full suite đạt 173/173 ca (`python -m pytest -q`, 01:06).

P2/P3 đã thêm alias `phuong_thuc_thanh_toan` và `kenh_ban` cho các header có nghĩa rõ, cùng `payment_method_profile` trong manifest/catalog. Profile ghi số dòng theo loại, số nhãn trống và nhãn chưa nhận diện; `column_mapping` giữ ví dụ cùng địa chỉ nguồn, còn catalog ngắn chỉ giữ số đếm. `debt_flow` nay giải alias tường minh của cột hình thức thanh toán và báo lỗi nếu cột được chỉ định không tồn tại. Đọc trực tiếp 66.469 dòng `biz_111/don_hang.csv` xác nhận `Bán qua` và `Phương thức TT` được nhận diện duy nhất, năm nhãn `cash`, `transfer`, `ewallet`, `cod`, `debt` đều được phân loại. Đây là kiểm tra một bảng train, chưa chứng minh mọi shop. Trong các phiên bản normalizer, cache stamp chỉ dùng phiên bản của chế độ compile đang chạy; ca kiểm thử xác nhận tăng phiên bản public export không làm build lại cache common. Full suite đạt 169/169 ca (`python -m pytest -q`, 06:08 sau khi cache làm mới).

P3 đã đưa nhận diện hình thức thanh toán từ normalizer public cũ sang `src/data/payment_method.py` dùng chung. `debt_flow` nhận `trả góp`, `mua chịu`, `công nợ` là ghi nợ theo rulebook; đơn COD được loại khỏi nợ lũy kế bằng cùng bộ nhận diện. Với phép tính nợ thêm/trả nợ, nhãn hình thức chưa xác định trên đơn có thể ảnh hưởng kỳ hỏi trả `unanswerable` thay vì bị bỏ khỏi phép tính. `debt_method_values` tường minh vẫn là cách chọn nhãn riêng của caller. Ca hồi quy mới kiểm tra nhãn, COD, đơn ngoài kỳ và nhãn lạ trong kỳ; full suite đạt 163/163 ca (`python -m pytest -q`, 01:16). Các phép biến đổi nghiệp vụ khác trong normalizer public cũ vẫn cần được chuyển và kiểm chứng trên train/public.

P3 đã bổ sung `src/data/sales_channel.py` để loại đơn qua sàn TMĐT nhất quán trong cả nợ lũy kế và nợ phát sinh/trả nợ. Bộ nhận diện đòi hỏi nhãn kênh sàn hoặc tên nền tảng cụ thể, không dùng chuỗi con `san` vốn có thể khớp nhầm `Sản phẩm tại quầy`. Bộ xuất public cũ cũng gọi cùng hàm; phiên bản normalizer tăng để cache xuất public được làm mới. Ca hồi quy xác nhận đơn qua sàn bị loại trong hai chế độ, nhãn gần giống vẫn được giữ và bộ xuất dùng cùng quy tắc. Full suite đạt 165/165 ca (`python -m pytest -q`, 06:57 sau khi cache làm mới).

Đợt kiểm tra P2 mới nhất đã bổ sung `transform` vào bảng `column_mapping` của SQLite runtime và file public đã xuất. Giá trị chưa được chứng minh giữ `unknown`; việc suy ra công thức cho các cột dẫn xuất vẫn là việc P2 còn mở. Đã xuất lại 14 DB public và DB tổng tại `databases/refactored/public_test_all.sqlite` từ bundle hiện tại, sau đó ghi lại 2.611 dòng mapping. DB tổng có 96 bảng dữ liệu, đủ mapping cho mọi cột vật lý, không có `__schema_metadata`, không có vi phạm FK và `PRAGMA integrity_check` trả `ok`. DBML tại `databases/refactored/public_test_all.schema.md` khớp tên bảng và cột của SQLite (97 bảng gồm mapping). Các bản trong thư mục con `public_test/` đã được đồng bộ.

Đường chung train/private đã có `semantic_aliases` trong manifest/catalog cho một số header có nghĩa rõ: địa chỉ, số điện thoại, mã/tên khách, số lượng và đơn giá. Tool chấp nhận alias để truy vấn cột nguồn, vẫn giữ header gốc trong bảng và mapping. Bảng gộp chỉ kế thừa alias nếu tất cả bảng thành viên ánh xạ tới cùng một cột. Nếu một bảng có hơn một cột cùng vai trò, `semantic_conflicts` ghi các ứng viên và không tạo alias cho vai trò đó. Các tên viết tắt `ĐG`, `SL`, `dc` cần thêm bằng chứng từ vai trò tiền hoặc giá trị; cột bị từ chối ghi lý do ở `semantic_review`. `UnitPrice` được nhận diện là tiền và parse thành số. Đối chiếu lại `biz_111` thấy `Addr` → `dia_chi`, `Phone` → `so_dien_thoai`, `ma_kh` → `ma_khach_hang`, `SL` → `so_luong`. Nhóm test semantic/ingestion/schema/query sau thay đổi đạt 53/53 ca. Đây mới là tập alias có độ chắc chắn cao; mapping ý nghĩa của các cột còn lại và quan hệ bảng vẫn cần xác minh.

P2 đã bổ sung parser số lượng tách khỏi bước nhận diện vai trò. Đường chung chỉ đổi kiểu cột khi `semantic_aliases` tìm được đúng một cột `so_luong` và ít nhất 80% giá trị có nghĩa parse được; token giống phần trăm hoặc phân số/ngày không bị nhận nhầm là số lượng. Manifest ghi tỷ lệ parse, ô lỗi cùng địa chỉ nguồn và token có một dấu phân cách trước ba chữ số; khi bằng chứng yếu, cột nguồn được giữ nguyên. `column_mapping.transform` đánh dấu `parse_quantity` khi phép đổi kiểu được áp dụng. Alias có bằng chứng header cho mã đơn, mã sản phẩm và trạng thái đơn đã được thêm; nếu hai cột cùng vai trò thì ghi conflict thay vì chọn một cột. Full suite trước ca bảo vệ phân số đạt 125/125 (`python -m pytest -q`, 07:59); nhóm test ingestion/semantic sau các thay đổi này đạt 30/30. Compile lại `biz_111` và `biz_125` từ cache tạm và dựng catalog thành công trước ca bảo vệ phân số. Quy tắc này còn cần kiểm tra rộng hơn trên train và không thay thế việc xác minh ngữ nghĩa từng schema.

P2 đã nối `invalid_money_rows` với tập dòng sau filter trong `aggregate`, `revenue_clean` và `debt_flow`. Khi ô tiền không parse được thực sự tham gia phép tính, tool trả `unanswerable` cùng địa chỉ nguồn thay vì bỏ ô đó khỏi tổng; nếu filter hoặc ngày cutoff loại dòng lỗi thì phép tính vẫn chạy. Kiểm tra gồm biến thể truy vấn, doanh thu, công nợ và sheet gộp; khi nguồn không có địa chỉ dòng, kiểm tra giữ cách xử lý thận trọng ở mức bảng. `aggregate` cũng đối chiếu ô tiền lỗi từ bảng tra cứu qua khóa join và địa chỉ dòng nguồn; giá lỗi ở một khóa không được dùng không chặn phép tính. Full suite sau ca join đạt 149/149 ca (`python -m pytest -q`, 00:59). Chuỗi tiền có một dấu phân cách trước ba chữ số vẫn được báo mơ hồ theo cột và cần quyết định theo ngữ cảnh schema.

P3 đã có `relationship_candidates` cho đường chung: so các cột cùng họ mã đơn, mã khách hoặc mã sản phẩm giữa bảng, giữ nguyên mã có số 0 đầu, báo số dòng và khóa khớp, tỷ lệ khớp, số khóa lặp bên bảng tra cứu và cảnh báo `lookup_not_unique`. Không tự tạo join từ báo cáo này. `biz_111` cho thấy `chi_tiet_don.Ma don` khớp 100% với `don_hang.Mã chứng từ`, `don_hang.Số KH` khớp 100% với `khach_hang.ma_kh`, và `chi_tiet_don.ID SP` khớp 100% với `san_pham.SKU`; các khóa tra cứu này duy nhất. `thanh_toan.Số HĐ` lặp nên chiều join lấy thanh toán làm bảng tra cứu không an toàn. `biz_123` có 88 chiều quan hệ ứng viên trên cả ba họ khóa, trong đó 21 chiều đạt điều kiện cấu trúc nhiều-một. Nhóm test profile/ingestion/query đạt 42/42 ca. Quan hệ qua tên, trả hàng và ngày snapshot còn cần kiểm chứng riêng; ngay cả quan hệ mã khớp hoàn toàn vẫn cần đối chiếu ngữ nghĩa nguồn.

Sau khi nhánh refactor đầu được merge, P3 đã tách phép nhận diện nhãn trạng thái đơn sang `src/data/order_status.py` dùng chung cho normalizer hiện hành và bộ xuất public cũ. Khi một cột trạng thái đơn có alias rõ ràng, manifest/catalog ghi số dòng hoàn thành, đang giao, huỷ, trả hàng, trống và chưa nhận diện; `column_mapping` giữ tối đa năm ví dụ nhãn lạ kèm địa chỉ nguồn. Không sửa giá trị trạng thái gốc. `revenue_clean` dùng cùng bộ nhận diện để trả `unanswerable` nếu nhãn lạ có thể ảnh hưởng tập đơn trong kỳ và filter đang hỏi; trạng thái huỷ/trả đã biết, kể cả nhãn không dấu hoặc dòng thiếu mã đơn, được loại khỏi doanh thu. Full suite trước ca thiếu mã đơn đạt 133/133 ca (`python -m pytest -q`, 00:42); nhóm test trạng thái/query sau ca này đạt 21/21. Compile thực `dev_003` qua đường chung tìm được hai bảng bán hàng có cột `Trạng thái giao`, cả hai báo `unknown_rows=0`.

P3 đã giới hạn việc dò phiếu trả số lượng âm xuyên sheet theo `combined_tables.source_tables` của manifest khi có bằng chứng phân mảnh. Cache trả hàng được phân vùng thêm theo bảng nguồn. Một bảng khác có tên cột và mã đơn trùng sẽ không làm đơn của bảng đang hỏi bị loại; cache cũ chưa có manifest vẫn dùng đường tương thích. Ca hồi quy có hai sheet bán và một bảng không liên quan cùng schema đạt; full suite đạt 135/135 ca (`python -m pytest -q`, 00:45).

P3 đã thêm parser quy tắc `1 đơn vị = N đơn vị cơ bản` theo từng sản phẩm từ README cho đường chung, giữ số dòng nguồn, giải chuỗi nhiều bước và báo quy tắc mâu thuẫn hoặc hệ số mơ hồ. `convert_units` nhận cột hệ số sẵn có như trước hoặc cặp cột sản phẩm/đơn vị để dùng quy tắc README; thiếu quy tắc hay trộn các đơn vị cơ bản không tương thích trả `unanswerable`. Tool từ chối nhân hệ số thêm một lần với cột số lượng đã ghi là quy đổi/cơ bản. Full suite trước ca chống quy đổi hai lần đạt 138/138 (`python -m pytest -q`, 04:25); nhóm test quy đổi/query sau ca này đạt 20/20. README thực của `biz_101` và `dev_001` mỗi shop tạo 136 quy tắc đã giải, không có dòng bị từ chối; `biz_102` ghi hệ số ở bảng nên vẫn dùng đường cột hệ số. Chưa kiểm chứng ngữ nghĩa quy đổi trên toàn bộ train/public.

P3 đã đổi khóa nhóm tên trong `aggregate` và khóa khách không có mã trong `debt_flow`: bỏ khác biệt hoa/thường, khoảng trắng và dấu câu nhưng giữ dấu tiếng Việt. Một cách viết không dấu chỉ được nối với tên có dấu khi nhóm đó có đúng một ứng viên có dấu; nếu `Tống` và `Tông` cùng xuất hiện, `Tong` không bị gộp tùy ý. Khách có mã vẫn theo mã. Bộ lọc `eq`/`in`/`contains` trên cột tên/nhãn chọn bản khớp có dấu trước; tìm không dấu chỉ dùng khi không có va chạm, nếu nhiều cách viết có dấu cùng khớp thì báo lỗi kế hoạch để agent sửa truy vấn. Bộ lọc mã, số và trạng thái giữ đường xử lý cũ. Full suite đạt 161/161 ca (`python -m pytest -q`, 01:37).

P3 tiếp tục dùng bộ nhận diện trạng thái chung trong `debt_flow`: một dòng huỷ sẽ loại cả mã đơn, còn đơn trả hàng vẫn được tính nợ theo rulebook. Nhãn trạng thái lạ trên đơn góp vào số nợ được trả `unanswerable`; đơn ngoài kỳ hoặc sau cutoff không chặn kết quả. Nếu các dòng cùng mã đơn có ngày hoặc tổng đơn mâu thuẫn trong phạm vi câu hỏi, tool cũng trả `unanswerable` thay vì chọn dòng đầu. Đơn hoặc khoản thu có tiền nhưng thiếu mã, kể cả chuỗi rỗng, được báo `unanswerable` khi nó có thể góp vào kết quả. Ngày đơn trống chỉ được bổ sung trong nhóm cùng mã và cùng file/sheet có đúng một ngày hợp lệ; ngày lỗi không được lấp. Ngày thu thiếu không được forward-fill vì mỗi khoản thu là sự kiện riêng; nếu có thể ảnh hưởng kết quả thì báo `unanswerable`. Chế độ `repayment` không bị chặn bởi đơn thiếu mã nếu khoản thu trong kỳ đều liên kết được. Các ca hồi quy về huỷ, nhãn lạ, nhiều dòng cùng mã, thiếu mã/ngày và cutoff đã được thêm; full suite đạt 156/156 ca (`python -m pytest -q`, 01:11). Việc xác định mức chi tiết dòng hàng so với tổng đơn trên mọi schema vẫn còn mở.

P3 hiện đã tách khối nạp bảng, join, lọc, thời gian, metric và evidence sang `src/domain/tools/query_engine.py`. Cả 16 tool đều có handler trực tiếp theo trách nhiệm tại `src/domain/tools/` (`discovery`, `temporal`, `inspection`, `calculations`, `ranking`, `debt`, `revenue`). `src/data/query_tools.py` còn là facade giữ `execute_tool`, `ToolPlanError` và các import helper cũ; adapter `_execute_legacy` đã bỏ. `src/domain/tools/registry.py` là nguồn chung cho tên, callable, mô tả và schema tham số mức trên. Prompt và enum guided JSON dùng registry qua `src/agents/prompts/tool_decision.py`; `docs/tools_reference.md` sinh từ registry bằng `python -m scripts.generate_tools_reference`. Schema tham số chỉ mô tả trường mức trên, còn cho phép trường bổ sung; điều kiện phụ thuộc và giới hạn giá trị vẫn do handler kiểm tra.

P1 đã tách bộ đọc CSV, Excel và SQLite sang `src/data/ingestion/` với helper header/năm dùng chung. `profiler.py` giữ các import cũ để scripts và tests hiện tại chạy, còn `compile_business_bundle` gọi bộ đọc mới. SQLite reader đóng connection kể cả khi lỗi và quote tên bảng; test riêng giữ mã `001`, cột gốc và địa chỉ dòng nguồn. Nhóm kiểm thử ingestion/dataset/pipeline liên quan đạt 33/33 ca. Phần profile và chuẩn hóa vẫn nằm ở các module hiện tại, chưa hoàn tất ranh giới P1/P2.

Script export SQLite gốc đã được nối lại với bộ đọc hiện hành và `_normalize_workshop_tables`, thay import của một hàm đã bị bỏ. Smoke test tạo DB cửa hàng và DB tổng từ CSV có mã `001` đạt; nhóm export/SQLite/ingestion đạt 23/23 ca. Full suite sau thay đổi này đạt 113/113 ca (`python -m pytest -q`, 01:38).

P0 đã tách đọc reference answers khỏi đường inference thông thường: `BatchPipeline` nạp câu hỏi ở chế độ input-only, không hiển thị đáp án đúng trong tiến trình từng câu, và chỉ đọc `answers.jsonl` để chấm sau khi worker kết thúc. Tùy chọn benchmark `--stratified` vẫn đọc loại đáp án ở bước chọn mẫu, không truyền reference vào solver. Test có đáp án train xác nhận solver chạy trước lần đọc reference.

P4 đã thêm `QuestionBudget` dùng chung cho tool agent, Python fallback và các retry tạm thời ở pipeline: mặc định 6 bước, 8 lần gọi model và 900 giây cho một câu; cấu hình qua CLI/env, trace ghi số đã dùng. Groq và vLLM nay tính từng HTTP request gửi lại vào cùng trần lời gọi; lần gọi đầu được tính ở `BudgetedClient`, mỗi lần gửi lại được tính ở provider trước khi gửi. ChatGPT Web vẫn tính mỗi lần gọi `chat_completion`. Trần thời gian bao cả thời gian chờ HTTP. Backend Groq tôn trọng `agent_mode=tools|code`; tool agent kiểm tra khả năng `start_conversation` và guided JSON trước khi gọi. Ca HTTP giả lập cho hai provider kiểm tra trần 1 và 2 lần gọi đã đạt; full suite sau thay đổi đạt 144/144 ca (`python -m pytest -q`, 01:02). `docs/pipeline_architecture.md` mô tả luồng hiện hành. Endpoint vLLM offline mặc định `localhost:8000` vẫn từ chối kết nối tại lần kiểm tra này, nên baseline PA chưa chạy.

P4 đã đổi đường inference mặc định của `compile_business_bundle` sang normalizer chung, không chọn theo tên split hoặc mã `dev_*`. Tham số tường minh `normalization_mode="legacy_public_export"` chỉ phục vụ việc tái xuất các SQLite public trước đây; cache stamp phân biệt hai mode. Test public giả lập xác nhận `dev_001` và một tên shop mới cho cùng bundle chung. Full suite trên trạng thái code ổn định đạt 129/129 ca (`python -m pytest -q`, 04:20); CLI help, tài liệu registry và `git diff --check` đều qua. Các cột nghiệp vụ dẫn xuất chỉ có ở normalizer public cũ vẫn cần chuyển thành phép biến đổi dựa trên khả năng dữ liệu trước khi coi P3/P4 là hoàn tất.

Smoke test đường inference chung trên 14/14 shop public đạt: không lỗi compile hoặc dựng catalog, `source_unaccounted=0`, warm cache dùng lại bundle. Báo cáo tại `benchmarks/public_common_smoke.json`. Báo cáo `benchmarks/ingestion_audit.json` trước đó đo train bằng đường chung và public bằng normalizer cũ, nên không dùng phần public của báo cáo đó để đánh giá các phép biến đổi ở đường inference mới. Hai báo cáo chỉ kiểm tra khả năng nạp và truy vết, chưa chứng minh độ đúng đáp án.

Full suite sau các thay đổi P0/P1/P4 đạt 123/123 ca (`python -m pytest -q`, 00:56); `git diff --check`, CLI help và kiểm tra tài liệu tool đều đạt. `python -m scripts.benchmark.audit_ingestion --output benchmarks/ingestion_audit.json` đã chạy cold compile, warm cache lookup và dựng catalog từ cache tạm cho cả 30 shop train và 14 shop public. Kết quả: 44/44 shop không lỗi, tổng `source_unaccounted=0`, `normalization_unresolved=0`, cold compile cộng dồn 1.016,041 giây và warm lookup cộng dồn 1,862 giây. Báo cáo chi tiết tại `benchmarks/ingestion_audit.json`. Các số này xác nhận đối soát dòng và khả năng dựng catalog trên dữ liệu hiện có; chưa chứng minh phép tính nghiệp vụ, PA hoặc Docker offline.

Sau đợt tách engine và toàn bộ handler, nhóm test query/registry/ingestion/alias/pipeline đạt 51/51 ca; full suite đạt 111/111 ca (`python -m pytest -q`, 00:54). `python -m scripts.generate_tools_reference --check` xác nhận tài liệu khớp registry. Đây là kiểm tra hồi quy code; chưa đo PA với model offline, chưa xác minh kết quả mọi câu nghiệp vụ và chưa nghiệm thu P3/P4/P5 tổng thể.

Đợt đầu đã sửa loader kiểm tra toàn cột Excel và toàn bộ mã CSV có số 0 đầu, thay nhánh làm sạch sổ sửa xe theo ID bằng điều kiện dựa trên schema, bổ sung nhận diện tiền từ header train theo vai trò bảng, đưa calendar vào fingerprint cache và giới hạn gộp bảng theo cùng họ nguồn cùng schema. Đường fallback cho train và split chưa biết đã có bước chuẩn hóa tiền theo vai trò header/bảng; manifest ghi cột rỗng, header nguyên văn theo vị trí, dòng trước header, dòng trống, dòng tổng/header lặp đã loại và giá tiền không parse được theo địa chỉ nguồn. CSV có ô nhiều dòng ghi địa chỉ dòng vật lý đầu của bản ghi. CSV trùng header được tách cột theo thứ tự; trường dữ liệu nằm ngoài độ rộng header được giữ trong cột sinh thêm. Excel ghi và loại header lặp. `source_row_audit` đối chiếu số bản ghi giữ/loại ở bước đọc. `normalization_row_audit` so địa chỉ nguồn với các bảng public sau chuẩn hóa, ghi lý do cho header lặp, dòng tổng, dòng trùng bị loại khỏi sales và dòng danh mục thực sự được lookup dùng để bổ sung thuộc tính; dòng thiếu lý do vẫn được đánh dấu. Hai nguồn cùng tên bảng được giữ dưới hai key riêng và không tự gộp. `column_mapping` trong manifest và tool truy vấn cho phép xem lại header/vị trí nguồn và phép parse; với normalizer public, header trùng tên chỉ là ứng viên và cột dẫn xuất được đánh dấu chưa xác minh. Tool tổng hợp trả `unanswerable` khi toàn bộ bảng nguồn được chọn báo cột đo rỗng. Các ca hồi quy tương ứng nằm ở `tests/test_profiler_ingestion.py`, `tests/test_row_lineage.py` và `tests/test_column_lineage.py`.

P0–P5 chưa nghiệm thu. P0 đã khóa pilot 120 câu, cohort theo shop/họ schema, bộ chấm theo shop/cohort/họ schema/loại đáp án và runner lưu cấu hình, hash code/nguồn, thời gian, bộ nhớ cùng số lần gọi model tại `benchmarks/train/`. Endpoint vLLM cục bộ chưa mở nên chưa chạy baseline bằng model offline. P2 đã nối mapping cột nguồn vào catalog, tool và SQLite runtime; mapping public chỉ là ứng viên khi có biến đổi hoặc nhiều nguồn, chưa được xác minh đầy đủ. Parser tiền hiện ghi token và số lần gặp cho chuỗi có một dấu phân cách trước đúng ba chữ số, vì ví dụ `1.000` có thể được hiểu là số thập phân hoặc một nghìn. `biz_125` có 39.271 giá trị như vậy ở `Amount` và 39.552 ở `Giá 1 đv`; hai cột này đã được đối chiếu theo ngữ cảnh ở ghi chú P2 phía trên; không suy rộng sang schema khác. P3 đã giữ trạng thái chưa xác định cho nhãn lạ và bổ sung các nhãn có bằng chứng từ public. Đường inference public nay dùng normalizer chung; normalizer theo `dev_*` chỉ còn phục vụ tái xuất SQLite public. Phép biến đổi nghiệp vụ chung vẫn chưa phủ hết dữ liệu và private test chưa có dữ liệu. Phần agent/provider, ngân sách retry/fallback và benchmark PA chưa hoàn tất. Các mốc bên dưới tiếp tục là điều kiện triển khai.

Kiểm tra compile trên dữ liệu thực đã hoàn tất cho cả 30 shop train và 14 shop public với 0 lỗi ở phiên bản trước thay đổi trạng thái. Lượt quét lại 14 shop public đã phát hiện các nhãn `đã lấy`, `đã xong`, `ok`, `khách mang trả`; sau bổ sung có căn cứ, compile lại ba shop bị ảnh hưởng `dev_005`, `dev_011`, `dev_014` không còn trạng thái chưa xác định. Với `dev_012`, SQLite runtime có mapping cho đủ 37/37 cột vật lý. Lần compile mới `dev_011` có 2 nguồn và tổng `unaccounted=0` ở bước đọc. Audit 14 shop public sau chuẩn hóa không còn dòng thiếu lý do: 848 dòng ở `dev_009` và 175 dòng ở `dev_014` được ghi lý do loại; 80 dòng `DanhSachThuoc` của `dev_005` thực sự tham gia lookup; 511 dòng `don_hang` của `dev_010` là dòng tổng. `dev_006` đã được compile lại sau thay đổi POS, cũng có `unresolved=0`. Kiểm tra tích hợp `dev_011` đối chiếu tổng và số NULL của các cột tiền giữa DataFrame, SQLite và DuckDB đã qua; ca tổng số tiền có phần lẻ kiểm tra cùng quy tắc `ROUND_HALF_UP` ở lớp trả lời cũng đã qua. Phần xác minh cách hiểu chuỗi tiền mơ hồ theo từng schema và độ chính xác trên mọi schema vẫn cần mở rộng. Full suite sau thay đổi báo cáo tiền mơ hồ đạt 101/101 ca. Đây là kiểm tra nạp, tạo bundle và hồi quy code; chưa xác nhận tính đúng của mọi quyết định giữ/loại, phép biến đổi nghiệp vụ hay điểm PA.

## 1. Mục tiêu và phạm vi

Xây dựng một đường xử lý đầu vào cho train, public test và private test. Pipeline tự đọc CSV, Excel, SQLite, README, rulebook và calendar của split đang chạy, rồi tạo dữ liệu truy vấn có kiểu và có truy vết. Mã doanh nghiệp chỉ dùng để định vị dữ liệu và phân vùng cache.

Private test chưa có trong workspace. Khả năng tổng quát hóa được kiểm tra bằng các shop train giữ riêng, biến thể schema và schema chưa nhận diện. Việc kiểm tra này cung cấp bằng chứng để đánh giá khả năng xử lý dữ liệu mới, chưa chứng minh được tính đúng trên mọi private test tương lai.

Kế hoạch này thay hướng tích hợp theo từng `dev_*` trong [plan refactor public](schema-refactor-plan.md). Các DB public đã refactor là tài liệu đối chiếu cần kiểm tra lại bằng nguồn gốc khi có khác biệt. Mục tiêu triển khai là tạo dữ liệu trung gian tự động từ đầu vào BTC cấp.

## 2. Khảo sát train và các yêu cầu rút ra

### Phạm vi khảo sát

Đã đọc README của 30 shop, đối chiếu rulebook train với public và kiểm kê câu hỏi. Train có 3.000 câu và 3.000 đáp án. Các loại đáp án gồm 1.884 number, 578 percent, 193 list, 145 date, 88 string, 70 unanswerable, 23 boolean và 19 table. Số câu mỗi shop dao động từ 40 đến 119, nên cần chấm cả toàn bộ câu lẫn trung bình theo shop.

Trong các thư mục shop có 128 file dữ liệu, gồm 107 Excel, 20 CSV và 1 SQLite, kèm 30 README. Nguồn SQLite là `biz_123/pos.sqlite`, có 17 bảng.

Khảo sát vật lý đọc trực tiếp nguồn, trước các bước loại dòng hoặc ép kiểu của loader. Số dòng, số ô có giá trị và kiểu ô được đếm trên toàn bộ bảng. Với Excel, vị trí header do bộ nhận diện hiện tại đề xuất. Ví dụ giá trị được giới hạn ở 12 giá trị khác nhau đầu tiên mỗi cột. Các nhãn tổng phát hiện bằng mẫu chữ chỉ là ứng viên cần xác minh.

Lượt quét Excel đọc giá trị cache với `data_only=True`, chưa tính lại công thức hoặc xác minh từng ô merge. Cột không có giá trị quan sát được cần kiểm tra công thức và header trước khi kết luận có thể ẩn. Khảo sát chưa kiểm chứng toàn bộ khóa và quan hệ join, các phép kiểm chứng đó thuộc P1–P3.

Lượt quét đã hoàn tất 128 file, thu được 339 bảng/sheet với 3.997.042 dòng không trống sau header và 3.184 vị trí cột. Đây là số dòng vật lý trước làm sạch, bao gồm các dòng tổng hoặc bản sao nếu có, và chưa phải số giao dịch. Trong 302 sheet Excel, bộ nhận diện chọn header ở dòng 1 cho 187 sheet, dòng 2 cho 34 sheet, dòng 3 cho 42 sheet và dòng 4 cho 39 sheet. Có 216 vị trí cột không có giá trị và 186 vị trí cột có nhiều kiểu ô Python, tính riêng từng bảng/sheet. Không có bảng rỗng trong lượt quét này.

Ví dụ `biz_102/DonHang_ChiTiet.xlsx`, sheet `T01_2025`, cột `Số lượng sản phẩm` có 3.361 ô số nguyên và 3.313 ô chuỗi. `biz_105/SoBanHang_1.xlsx`, sheet `Thang 02 2025`, cột `Ngày giao dịch` có 3.291 ô chuỗi và 3.197 ô số nguyên, gồm `01/02/2025` và Excel serial `45689`.

Mẫu nhận diện chữ tổng gắn cờ 1.936 dòng ứng viên, nhưng có false positive đã xác minh. Trong `biz_109/DuLieuBanHang.xlsx`, sheet `DanhSachKhachHang`, sáu tên khách họ Tống như `Tống Nhung Phúc` bị khớp với `tong` sau bỏ dấu. Vì vậy số ứng viên này không được dùng làm số dòng cần xóa. Ca hồi quy cần bảo vệ tên khách này và yêu cầu nhiều bằng chứng trước khi phân loại dòng tổng.

### Các cấu trúc phải hỗ trợ

- `biz_101`, `biz_114`, `biz_125` dùng file phẳng, mỗi dòng là một dòng hàng trong đơn. Cần phân biệt số dòng hàng với số đơn.
- `biz_102`, `biz_103`, `biz_104`, `biz_121`, `biz_122` có Excel chi tiết đơn và bảng quy đổi. README của `biz_102`, `biz_104` nêu liên kết sản phẩm qua tên. Cần nhận diện các sheet cùng cấu trúc và xác minh tên sản phẩm đủ để join.
- `biz_105`, `biz_117` dùng sổ theo tháng. README xác định dòng số lượng âm cùng mã đơn là trả hàng. Trạng thái phải xét xuyên sheet, kể cả phiếu trả sau ngày hỏi theo ngoại lệ trong rulebook.
- `biz_107`, `biz_113`, `biz_126` không ghi mã đơn hoặc tên khách. Cột định danh dòng có thể phục vụ truy vết, nhưng dữ liệu này chưa đủ để suy ra số đơn hay khách duy nhất.
- `biz_110` có một dòng mỗi hóa đơn và thiếu chi tiết mặt hàng. Pipeline cần mô tả mức chi tiết của bảng để agent đánh giá câu hỏi về sản phẩm.
- `biz_108`, `biz_119`, `biz_120`, `biz_128` có các file liên kết qua mã. Cần phân biệt header hóa đơn, chi tiết hóa đơn, danh mục và sự kiện thanh toán.
- `biz_111`, `biz_127`, `biz_129` có nhiều bảng và biến thể tên cột. Ví dụ README `biz_111` mô tả `Số KH`, `ma_kh`, `Mã chứng từ`, `Ma don`, `Số HĐ`, `SKU`, `ID SP`. Vai trò của cột phải dựa vào ngữ cảnh bảng và tài liệu.
- `biz_112`, `biz_118`, `biz_130` có sổ chi tiết với thông tin cấp đơn lặp ở nhiều dòng. Cần kiểm tra tính nhất quán trước khi tổng hợp về một dòng mỗi đơn.
- `biz_115`, `biz_116` liên kết danh mục qua tên hàng. Tên gần giống hoặc khớp sau bỏ dấu chưa đủ chứng minh hai thực thể là một.
- `biz_106`, `biz_109`, `biz_123` có dữ liệu POS. SQLite của `biz_123` có các bảng đơn, chi tiết, thanh toán, trả hàng, lô, tồn và danh mục. `TenGoi` xuất hiện ở nhiều loại thực thể, còn `ChietKhau` xuất hiện ở cả cấp đơn và dòng hàng.
- `biz_124` trộn Excel phần mềm, sổ tay và CSV tồn kho. README ghi `Tong tien` là số phải trả cả đơn, `Số tiền thu` là từng lần thu và `Còn nợ` là snapshot cuối dữ liệu. Chúng cần ba ý nghĩa riêng để tính đúng công nợ theo ngày.

Các mã shop trên là địa chỉ của bằng chứng và bộ ca kiểm thử. Quy tắc runtime phải nhận diện chính các thuộc tính cấu trúc tương ứng.

### Ví dụ giá trị và kiểm tra code trên train

Đọc trực tiếp các dòng đầu của CSV cho thấy `biz_101/ban_hang.csv` có tiền `560,000` và ngày `1 thg 6 2025`. `biz_111/don_hang.csv` trộn ngày dạng chữ với Excel serial `45658` ngay trong cột `NgayBan`. `biz_129/chi_tiet_don.csv` có tiền `50.000đ`, `99.000đ`. Như vậy kiểu chuỗi của CSV chưa đủ để quyết định kiểu nghiệp vụ.

Gọi `is_money_column()` hiện tại với header thực tế cho kết quả chưa nhận diện tiền ở `Chưa trả`, `Tổng bill`, `Còn lại`, `T.Tiền`, `Giá niêm yết`, `Giá trị`, `Dư nợ`, `Phải thu`, `Tiền bán` trong các bảng tương ứng của `biz_110`, `biz_111`, `biz_127`, `biz_129`. Đây là phép kiểm tra nhận diện tên cột, chưa phải phép đo tỷ lệ parse đúng trên toàn bộ dữ liệu. Việc bổ sung vai trò từ README và quan hệ bảng cần đi trước ép kiểu đại trà.

### Rulebook và dữ liệu thiếu

Train và public cùng có quy tắc khách theo mã khi có mã, cùng ngoại lệ trả hàng sau ngày hỏi, và cùng quy tắc dùng giá vốn ghi trên dòng bán để tính lãi gộp. Public bổ sung hoặc làm rõ nhiều mục về ca thu tiền, topping, mẹ và bé, sửa xe và điện thoại. Plan cần lưu phiên bản và nội dung quy tắc theo split, thay vì đưa toàn bộ quy tắc public thành mặc định chung. Nguồn đối chiếu là [rulebook train](../datasets/train/rulebook.md) và [rulebook public](../datasets/public_test/rulebook.md).

Cột toàn trống có thể là thông tin về khả năng trả lời. Ví dụ README `biz_108` ghi rõ `Giới tính` và `Trạng thái HĐĐT` trống. Có thể ẩn chúng khỏi phần schema ngắn gửi model, đồng thời giữ mô tả thiếu dữ liệu và tiêu đề nguồn để agent biết giới hạn.

## 3. Khoảng cách trong code hiện tại

- `src/data/profiler.py` chỉ bật normalizer cho `public_test` và danh sách `SUPPORTED`. Nhánh fallback còn chọn xử lý theo `dev_012`.
- `src/data/schema_normalizer.py`, `money_columns.py`, `sqlite_columns.py` và script xuất mapping có quy tắc theo mã shop hoặc bảng của từng shop. Cần chuyển điều kiện sang vai trò bảng, bằng chứng nguồn và quy tắc đọc từ tài liệu.
- Loader Excel đang xem 200 dòng đầu khi quyết định cắt cột cuối trống. Loader CSV chỉ kiểm tra 100 giá trị đầu khi bảo vệ mã có số 0 đầu. Phải kiểm tra toàn cột trước thao tác có thể mất dữ liệu.
- Bộ nhận diện dòng tổng dùng từ khóa và độ thưa. Cần thêm bằng chứng về vị trí, khóa, nội dung header và quan hệ với vùng dữ liệu, đồng thời ghi lại dòng bị loại.
- `order_status()` đang trả `hoàn thành` cho chuỗi không rỗng chưa khớp các mẫu còn lại. Khi gặp nhãn mới ở private test, cần giữ trạng thái chưa xác định và tham chiếu tài liệu để xử lý.
- `query_tools.py` đã xử lý dòng trả hàng số lượng âm. Cần xác định một nơi sở hữu phép biến đổi để tránh áp dụng lần nữa sau normalizer.
- `DatasetSplit.load()` có đọc `answers.jsonl` phục vụ chấm và chọn mẫu train. Cần bảo đảm reference chỉ thuộc đường đánh giá, không đi vào prompt, công cụ truy vấn hoặc normalizer.

Tái sử dụng parser tiền/ngày trong `dm_helpers.py`, bộ đọc hiện có, `BusinessStore`, writer SQLite và evaluator. Trước khi tái sử dụng cần kiểm tra giới hạn, đặc biệt độ chính xác số tiền lớn và giả định năm khi ngày thiếu năm.

## 4. Thiết kế pipeline

### 4.1. Đọc nguồn và ghi provenance

Đọc nguồn ở chế độ chỉ đọc. Mỗi ô hoặc cột có địa chỉ nguồn gồm file, sheet/table, hàng header, vị trí cột và tiêu đề nguyên văn. Mỗi dòng có định danh truy vết ổn định trong cùng fingerprint nguồn. Với SQLite, dùng khóa nguồn khi có và chỉ rõ phạm vi ổn định của ordinal khi thiếu khóa.

Giữ cả header trùng, header nhiều tầng và tên sau làm sạch. CSV cần kiểm tra encoding, delimiter, số trường lệch và hàng header lặp. Excel cần nhận diện banner, ô merge, ngày serial theo epoch workbook, công thức và giá trị cache thiếu. Khi vị trí header mơ hồ, lưu các ứng viên và cho phép truy vấn vùng nguồn.

### 4.2. Profile và kiểu dữ liệu

Quét toàn bảng để xác nhận cột rỗng, tính duy nhất, kiểu trộn và các giá trị ngoài miền dự kiến. Dùng mẫu để gợi ý vai trò cột, sau đó kiểm chứng trước khi áp dụng phép biến đổi.

Chỉ ép kiểu tiền khi vai trò tiền được xác định từ header, README hoặc quan hệ bảng. Tách tiền, số lượng, phần trăm, mã và số điện thoại. Dùng parser tiền chung cho chữ số, dấu phân cách, đơn vị `k`/`tr`, giá trị âm và khoảng trắng. Lưu giá trị gốc và trạng thái parse khi lỗi hoặc mơ hồ. Tiền nguyên có thể dùng INTEGER trong SQLite, phần lẻ cần quy ước độ chính xác rõ ràng và kiểm tra giới hạn trước khi chọn REAL.

Ngày thiếu năm chỉ bổ sung năm khi có bằng chứng từ sheet, file hoặc tài liệu. Giữ riêng ngày đặt, thu tiền, giao hàng và snapshot. Mã có số 0 đầu giữ dạng chuỗi. Chuẩn hóa Unicode phục vụ so khớp phải bảo toàn tên gốc để trả kết quả.

### 4.3. Nhận diện ý nghĩa và quan hệ

Tạo mô tả vai trò bảng và cột, mức chi tiết của một dòng, ứng viên khóa, quan hệ và căn cứ cho từng quyết định. Các vai trò như đơn hàng, dòng hàng, danh mục, thanh toán và tồn kho là tùy chọn. Bảng chưa nhận diện vẫn được đưa vào catalog truy vấn với schema nguồn.

Tên file và tiêu đề là gợi ý để xác định vai trò. Các điều kiện áp dụng phải mô tả thuộc tính nghiệp vụ có thể kiểm chứng trên shop mới. Kiểm tra review cần phát hiện cả trường hợp thay mã shop bằng một tổ hợp tên file đặc trưng nhưng vẫn chọn cố định quy tắc của shop đó.

Quy tắc xác định chắc chắn bằng cấu trúc chạy bằng code. Khi thiếu căn cứ, agent offline có thể đề xuất mapping có cấu trúc từ README, rulebook và schema. Code kiểm tra cột tồn tại, điều kiện join, cardinality và bảo toàn số liệu trước khi chấp nhận. Confidence của model đơn lẻ chưa đủ để bỏ dữ liệu hoặc gộp thực thể.

Mỗi phép join cần xác định khóa và phạm vi của khóa, kiểm tra trùng phía danh mục, tỷ lệ không khớp, số dòng và tổng tiền trước/sau. Nếu mã đơn lặp qua kỳ, chỉ tạo khóa ghép khi phạm vi được xác minh. Bảng không có mã đơn tiếp tục có mức chi tiết dòng nguồn.

### 4.4. Biến đổi và lớp truy vấn

- Gộp các sheet hoặc file phân mảnh khi chúng có cùng ý nghĩa, kiểu dữ liệu tương thích và phạm vi nguồn rõ ràng. Ghi lại nguồn của từng dòng và các phần chồng lặp.
- Forward-fill chỉ trong nhóm đã xác định và chỉ với thuộc tính của nhóm. Ngày, khách hoặc trạng thái ở đơn trước không được lan sang đơn mới.
- Phân biệt dòng tổng, header lặp, bản sao xuất trùng và giao dịch hợp lệ giống nhau. Mọi dòng bị loại có lý do và địa chỉ nguồn.
- Chuẩn hóa trạng thái theo nhãn nguồn và rulebook. Nhãn chưa hiểu được giữ trạng thái chưa xác định. Trả một phần, doanh thu và công nợ là các quy tắc khác nhau.
- Giữ mã khách khi nguồn có mã, dùng tên khi tài liệu cho phép xác định theo tên. Gộp cột cần chứng minh cùng ý nghĩa và cùng giá trị, không chỉ cùng tên sau bỏ dấu.
- Quy đổi số lượng có đơn vị nguồn, đơn vị đích và hệ số. Khi đã có số lượng cơ bản, kiểm tra để tránh nhân hệ số lần thứ hai.
- Tách sự kiện khỏi snapshot. Dữ liệu nợ hoặc tồn cuối kỳ không tự cung cấp số dư ở một ngày quá khứ.

Lớp truy vấn cung cấp các cột chuẩn đã xác minh và đường truy cập nguồn. `column_mapping` trong SQLite lưu quan hệ nhiều nguồn tới một cột chuẩn, vai trò, phép biến đổi và tình trạng cột. Cột ẩn vì rỗng vẫn có bản ghi mapping. Cột dẫn xuất ghi các đầu vào và công thức, thay vì gán một tiêu đề Excel giả.

Tên SQL được tạo xác định từ vai trò hoặc tiêu đề nguồn. Nếu hai cột cùng ra một tên nhưng chưa đủ căn cứ gộp, giữ cả hai bằng định danh nội bộ riêng và hậu tố ổn định. Mapping dựa vào vị trí cột nguồn để phân biệt cả trường hợp header nguyên văn bị trùng.

Khi xuất đáp án, phân biệt tiêu đề nguồn và nhãn chỉ tiêu tính toán. Chọn tên theo ý nghĩa câu hỏi và định dạng đáp án, dùng mapping để truy vết. Không chọn tùy ý tiêu đề đầu tiên nếu một cột có nhiều nguồn.

Manifest kỹ thuật nằm trong cache. SQLite chứa dữ liệu truy vấn và bảng mapping theo yêu cầu hiện tại. DuckDB và SQLite sử dụng cùng bundle và cùng mô tả kiểu. Fingerprint gồm nội dung nguồn, README, rulebook, calendar và phiên bản pipeline. Cache được tạo ở thư mục tạm rồi công bố sau khi kiểm tra để có thể chạy lại an toàn.

Bundle dùng chung giữ toàn bộ trục thời gian. Các phép tính phụ thuộc câu hỏi nhận `as_of_date` lúc truy vấn, bao gồm ngoại lệ về trạng thái trong rulebook. Cache kết quả theo ngày phải có ngày hỏi và phiên bản quy tắc trong khóa. Nếu model tham gia đề xuất mapping, cache còn ghi model, prompt, cấu hình giải mã và quyết định đã qua kiểm chứng.

## 5. Trình tự triển khai và nghiệm thu

### P0 — Chốt baseline và bộ đánh giá

- Lưu danh sách câu, phiên bản model, prompt, seed, backend và cấu hình chạy. Chạy baseline trên train bằng đường đọc hiện tại và model offline dự kiến nộp.
- Khởi đầu bằng một pilot khoảng 120 câu phủ 30 shop và các loại đáp án, lưu cố định danh sách câu để so sánh. Sau khi đường chạy ổn định, chạy đủ 3.000 câu để ghi baseline toàn bộ train và đánh giá phiên bản chuẩn hóa được chọn.
- Chia nhóm theo shop và họ schema. Khóa trước danh sách dùng phát triển và danh sách đánh giá, giữ đại diện các dạng CSV, Excel nhiều sheet, SQLite, thiếu khóa và đa nguồn.
- Thêm một lượt giữ riêng cả họ schema để đo trường hợp cấu trúc mới, bên cạnh lượt giữ riêng shop có cấu trúc quen thuộc. Không chỉnh quy tắc theo kết quả của lượt giữ riêng rồi báo lại cùng lượt đó như đánh giá độc lập.
- Đã khảo sát schema toàn bộ train nên tập giữ riêng ở đây đo khả năng chuyển quy tắc giữa shop, chưa phải tập schema hoàn toàn chưa từng quan sát. Bổ sung biến thể schema có kiểm soát để kiểm tra khả năng thích nghi.
- Báo cáo PA, đúng/sai/abstain/unanswerable, thời gian, bộ nhớ và số lần gọi model theo shop và loại câu. Dùng cùng tập câu khi so sánh trước/sau.

Hoàn thành P0 khi có kết quả baseline tái lập được và danh sách lỗi phân loại thành đọc dữ liệu, schema, nghiệp vụ, truy vấn hoặc định dạng đáp án.

### P1 — Làm bộ đọc chung và provenance

Sửa `profiler.py` để bảo toàn nguồn, phát hiện header và profile toàn cột. Chuẩn hóa cấu trúc bundle và nối vào `BusinessStore`. Thêm ca hồi quy cho cột chỉ có dữ liệu sau dòng 200, mã có số 0 xuất hiện sau mẫu đầu, header trùng và nguồn rỗng.

Nghiệm thu bằng cách mở đủ 30 shop train và 14 shop public. Mỗi dòng nguồn được truy vết tới dòng giữ lại hoặc lý do loại. Bảng chưa nhận diện vẫn truy vấn được. Nguồn không bị ghi đè.

### P2 — Chuẩn hóa kiểu và mapping

Tách nhận diện vai trò khỏi parser trong `money_columns.py`, `sqlite_columns.py`. Tổng quát hóa script mapping, dùng provenance từ lúc đọc để tránh đọc header lần nữa bằng một logic khác. Kiểm tra số tiền, số lượng, phần trăm, ngày và mã trên các giá trị có kỳ vọng được xác minh.

Nghiệm thu khi giá trị hợp lệ parse đúng, mọi giá trị mơ hồ có báo cáo, mapping phủ toàn bộ cột xuất và trường hợp chưa parse không âm thầm biến thành số 0. So sánh truy vấn số học giữa DataFrame, SQLite và DuckDB với cùng quy tắc làm tròn.

### P3 — Quan hệ và biến đổi có điều kiện

Tách các phép biến đổi tái sử dụng từ `schema_normalizer.py` khỏi bộ chọn theo shop. Bổ sung bước nhận diện, kiểm chứng và lưu mô tả schema. Dùng helper cũ khi các giả định phù hợp với mô tả này. Cập nhật `query_tools.py` để áp dụng mỗi phép chuẩn hóa đúng một lần.

Nghiệm thu các ca thiếu mã đơn, join theo tên không duy nhất, nhiều dòng mỗi đơn, nhiều khoản thu mỗi đơn, trả hàng xuyên sheet, quy đổi đơn vị và snapshot theo ngày. Khi thiếu dữ liệu phải giữ trạng thái chưa xác định hoặc cung cấp bằng chứng cho `unanswerable`.

### P4 — Tích hợp cùng đường chạy và bỏ rẽ nhánh theo ID

Nối pipeline chung vào `compile_business_bundle()` cho mọi split. Cập nhật writer, catalog, công cụ truy vấn và script export theo mô tả bundle chung. Bỏ logic chọn nghiệp vụ theo `SUPPORTED`, tiền tố split, mã shop và danh sách cột riêng cho từng shop trên đường inference.

Kiểm tra đổi tên thư mục shop và cập nhật tham chiếu đầu vào phải cho cùng kết quả. Kiểm tra thêm đổi thứ tự cột, file, sheet, thêm cột vô nghĩa, biến thể định dạng tiền và chia/gộp phân mảnh tương đương. Với đổi tên cột, cập nhật tài liệu và mapping đồng bộ để giữ ý nghĩa.

### P5 — Benchmark và điều kiện phát hành

- Chạy so sánh baseline với chuẩn hóa kiểu, sau đó với các biến đổi nghiệp vụ đã kiểm chứng. Đo riêng chi phí đọc và chuẩn hóa, chạy model và truy vấn.
- Điều kiện phát hành đề xuất là PA trên tập giữ riêng không giảm, mọi thay đổi đúng thành sai đều được điều tra, và các ca thiếu dữ liệu, join, tiền/ngày cùng định dạng table đều qua kiểm thử.
- Public phục vụ kiểm tra cấu trúc và các bất biến. Những DB public được sửa trước đây cần được đối chiếu nguồn khi có khác biệt. Đánh giá độ đúng có đáp án thực hiện trên train.
- Chạy Docker offline với đầu vào mount read-only, kiểm tra đầu ra và log, thử khởi động lại giữa lúc tạo cache. Thời gian chuẩn hóa nằm trong ngân sách xử lý toàn private test của BTC. Đo cold start và warm cache riêng.
- Khi private test phát hành, pipeline tự profile và xử lý bằng code đã đóng băng. Schema chưa biết đi qua đường truy vấn nguồn, các tính năng đòi hỏi dữ liệu thiếu được báo rõ.

## 6. Quyết định cần giữ trong quá trình triển khai

Phạm vi trước mắt là pipeline và đánh giá. Fine-tune chỉ được cân nhắc sau khi baseline và phân loại lỗi cho thấy hạn chế lặp lại ở model. Việc chuẩn hóa train là một phần của đường chạy chung, được kiểm chứng bằng đáp án train và các bất biến dữ liệu.

Thứ tự ưu tiên là P0, P1, P2, rồi P3 theo nhóm lỗi quan sát được. P4 và P5 quyết định mức sẵn sàng để nộp. Nếu thời gian hạn chế, ưu tiên bộ đọc đúng, mapping đầy đủ và công cụ truy vấn nguồn trước các cột nghiệp vụ tính sẵn.

## 7. Các mâu thuẫn đã xử lý khi hợp nhất

1. **Class và OOP.** Theo lựa chọn của người dùng, dùng class khi cần trạng thái, quản lý connection, cache, vòng đời client hoặc dependency injection. Parser, phép lọc và biến đổi thuần tiếp tục dùng hàm. Một tool đơn giản có thể là callable đăng ký trong dictionary. Chỉ thêm `Protocol` khi có nhiều implementation hoặc cần fake trong kiểm thử. `LanguageModelClient` và `BackendFactory` đã có trong `src/app/backends.py`, cần tái sử dụng trước khi tạo interface mới.
2. **Cấu trúc package.** Giữ các ranh giới hiện tại `app`, `data`, `domain`, `agents`, `providers`, `runtime`. Tách file lớn theo trách nhiệm bên trong các package này. Đề xuất chuyển đồng loạt sang `src/modules`, cùng một `core/constants.py` và `common/utils` chứa mọi thứ, được thay bằng các module có phạm vi rõ ràng.
3. **Mức chắc chắn về luật và private test.** Bỏ khẳng định “100% hợp lệ”, “thích ứng hoàn hảo” hoặc chắc chắn bị loại khỏi cuộc thi. Điều kiện thiết kế xuất phát từ luật trong workspace, còn quyết định chấp nhận cuối cùng thuộc BTC. ID hợp lệ cho đọc thư mục, lọc tập chạy, checkpoint và truy vết. Kiểm tra cần tập trung vào việc ID có quyết định thuật toán hoặc đáp án hay không. Nguồn là [luật cuộc thi](competition_info/rules.md).
4. **Gộp sheet và fill.** Header giống nhau hoặc tên sheet giống tháng chỉ tạo ứng viên. Cần thêm mức chi tiết, phạm vi mã, dấu hiệu phân mảnh và tính tương thích. Forward-fill phải có ranh giới nhóm được xác định trước.
5. **Fuzzy matching.** Bỏ quy tắc tự gộp nhân sự theo token cuối của tên. So khớp mờ chỉ trả ứng viên. Gộp thực thể cần mapping nguồn hoặc bằng chứng duy nhất phù hợp tài liệu. Tên khách khác chữ hoặc số phải tuân thủ rulebook của split.
6. **Chuẩn hóa tên và trạng thái.** Bỏ dấu phục vụ tìm ứng viên, có va chạm phải giữ cột hoặc thực thể riêng. Ca tên họ Tống trong khảo sát minh họa nguy cơ. Nhãn trạng thái mới cần giữ chưa xác định. Khách lẻ, topping và size áp dụng theo vai trò cùng rulebook, không bật chỉ vì một regex khớp.
7. **Khử trùng và loại cột.** Giữ thông tin nguồn và lý do thay đổi. Hai dòng giống nhau có thể là hai giao dịch. Cột trống cần giữ mô tả thiếu dữ liệu trong mapping/catalog dù được ẩn khỏi schema ngắn.
8. **Hợp đồng dữ liệu.** Câu hỏi đầu vào gồm `id`, `business_id`, `question`, `as_of_date`. Loại đáp án tham chiếu nằm ở đường đánh giá. `expected_type` nếu dùng trong inference phải được suy ra từ câu hỏi, không lấy từ `answers.jsonl`.
9. **Kiểm thử và tiêu chí cấu trúc.** Bỏ số lượng test cố định 52 và mục tiêu mọi file dưới 150 dòng hoặc facade dưới 30 dòng. Khi triển khai phải ghi baseline suite thực tế, giữ API callers đang dùng và kiểm tra hành vi. Giữ `__init__.py` nếu cần cho import/package, chỉ xóa sau khi kiểm tra packaging và các entry point.
10. **Phát hiện hardcode.** Tìm chuỗi ID là công cụ rà soát ban đầu, cần phân loại kết quả và kiểm tra đường gọi. Test đổi ID, tên file và schema bổ sung cho review. Nhận diện một shop qua tổ hợp tên file cố định rồi áp quy tắc riêng cũng cần loại bỏ.

## 8. Kiến trúc code và hợp đồng cần triển khai

### Ranh giới module

- `src/app/` sở hữu CLI, cấu hình, composition, scheduling, checkpoint và báo cáo. `pipeline.py` gọi compiler, agent và serializer qua hợp đồng rõ ràng.
- `src/data/ingestion/` chứa CSV, Excel và SQLite readers đã tách từ `profiler.py`. `profiler.py` giữ entry point tương thích trong giai đoạn chuyển đổi.
- `src/data/normalization/` dự kiến chứa profile, nhận diện vai trò, mapping, validation và các phép biến đổi có điều kiện. `schema_normalizer.py` được thay dần khi đường chung vượt kiểm thử tương đương và ca thiếu schema.
- `src/data/data_store.py` sở hữu kho dữ liệu và connection. `sqlite_export.py` xuất từ cùng bundle. Parser trong `dm_helpers.py` chỉ tách sang module chuyên trách khi phần dùng chung và caller đã được xác định.
- `src/domain/tools/` chứa query engine, aggregate/rank, so sánh, công nợ và các handler đã tách từ `query_tools.py`; registry dispatch từng tool. `query_tools.py` giữ `execute_tool(store, plan)` và import cũ bằng facade trong giai đoạn chuyển tiếp. Hàm công cụ dùng cùng `ToolContext` khi thực sự có các dependency chung.
- `src/domain/` tiếp tục sở hữu thời gian, rulebook, serializer, kiểm chứng kết quả và evaluator. `as_of.py` được tổng quát hóa theo vai trò bảng và đối chiếu hành vi trước khi di chuyển.
- `src/agents/prompts/` đã tách hướng dẫn tool và schema quyết định khỏi vòng lặp agent. Tên tool, mô tả, schema tham số và callable dùng một nguồn đăng ký để tránh lệch prompt với implementation.
- `src/providers/` giữ client và lifecycle hiện tại. `src/runtime/` sở hữu thực thi code với giới hạn thời gian, tài nguyên và quyền truy cập. Cấu hình inference nộp phải chạy offline.

Luồng phụ thuộc chính là app gọi data và agents, agent gọi tool/domain và runtime. Data ingestion không import agent hoặc provider. Nếu nhận diện mapping cần model, app truyền hàm hoặc protocol vào bước đó. Scorer và reference answers nằm ngoài context inference.

### Hợp đồng tối thiểu

Các cấu trúc mới chỉ được tạo khi có caller sử dụng. `dataclass` phù hợp với bundle và context bất biến, dictionary có schema kiểm tra phù hợp với JSON tool plan. Validator cần giới hạn kiểu, cột/bảng tồn tại và phạm vi thao tác.

- `SourceColumn` lưu địa chỉ và header nguyên văn.
- `TableProfile` lưu số dòng, kiểu, độ rỗng, vai trò ứng viên, mức chi tiết và khóa ứng viên.
- `ColumnMapping` lưu cột chuẩn, một hoặc nhiều nguồn, phép biến đổi, căn cứ và trạng thái xác minh.
- `NormalizedBundle` chứa bảng, mapping, manifest, các khả năng có/thiếu và fingerprint.
- `QueryContext` chứa ngày hỏi, rulebook/calendar hiện tại và quyền truy cập bundle.
- `ToolPlan`/`ToolResult` được kiểm tra ở biên thực thi. Lỗi giữ mã, thông điệp, khả năng retry và provenance có liên quan. Serializer bảo toàn định dạng submission hiện hành.

Chưa ép mọi tool sang một envelope mới ngay khi tách file. Facade hoặc adapter bảo toàn payload hiện có, rồi chuyển từng caller bằng kiểm thử hợp đồng. Các hàm private được tests/scripts import cũng thuộc phạm vi kiểm tra trước khi bỏ.

### Vòng agent và thực thi

Agent khám phá catalog, xác định nguồn và quy tắc, tạo plan, thực thi, kiểm tra kiểu/đơn vị/phạm vi rồi đóng gói đáp án. Khi tool hoặc code lỗi, phản hồi lỗi ngắn và cho sửa trong ngân sách xác định. Ngân sách tổng gồm số bước, lần gọi model, retry và thời gian toàn câu, tránh retry lồng nhau kéo dài vô hạn.

Thành công thực thi chưa chứng minh đúng nghiệp vụ. Kiểm chứng bằng schema, mức chi tiết, căn cứ thời gian và các bất biến thích hợp. `unanswerable` cần bằng chứng dữ liệu không đủ. Lỗi hệ thống hoặc hết ngân sách xử lý qua cơ chế retry/abstain theo hợp đồng hiện hành.

Few-shot chỉ lấy từ nguồn train được phép và phần development đã chốt. Kiểm tra `few_shot_router.py` cùng prompt bank hiện tại, đặc biệt mẫu điều kiện trạng thái và tên cột cố định. Context không được chứa đáp án của câu đang đánh giá hoặc shop giữ riêng. Nội dung README và ô dữ liệu được coi là dữ liệu tham chiếu, không được mở rộng quyền chạy code hay ghi đè chỉ dẫn hệ thống.

## 9. Tham khảo năm repository

Đã đọc mã nguồn tại các commit dưới đây ngày 10/11/2026. Ngày ghi là ngày commit HEAD khi khảo sát, thay cho các ngày trong danh sách ban đầu. Chưa chạy benchmark hoặc bộ test của các repo tham khảo. Các quyết định áp dụng là đánh giá thiết kế cho workspace hiện tại.

### deckardLong/datamate-agent

Commit `81046d2cd43330bdef8f4638a008891b60096537`, ngày 08/11/2026. Có MIT LICENSE ở root. Tham khảo cách tách loader/schema/profile và thuật toán chia tải theo số câu cùng quy mô dữ liệu. Áp dụng schema card và profile trước, chỉ thử chia tải có trọng số nếu profiling cho thấy worker mất cân đối. [Pipeline](https://github.com/deckardLong/datamate-agent/blob/81046d2cd43330bdef8f4638a008891b60096537/code_member_a/core.py) · [Sharding](https://github.com/deckardLong/datamate-agent/blob/81046d2cd43330bdef8f4638a008891b60096537/code_member_a/sharding.py)

Snapshot có danh sách loại riêng `diz_114`, một fingerprint dùng tên/kích thước/mtime, và import `.io_loader` trong khi tree đã tải có `io_loaders.py`. Những điểm này cần kiểm tra khi chạy thực tế. Thiết kế của mình dùng fingerprint nội dung cùng rulebook/calendar và kiểm thử entry point, không suy từ README rằng pipeline đã chạy đúng.

### dakiemdarktharr/NoSleepClub_zalohacks_datamate

Commit `f14edd345921e5d17874f5a361d0bb10b4b55ce1`, ngày 02/11/2026. Có MIT LICENSE ở root. Tham khảo harness tách inference khỏi reference answers, manifest hash đầu vào và validator kiểm tra membership/duplicate IDs của submission. Áp dụng vào P0 và P5. [Baseline runner](https://github.com/dakiemdarktharr/NoSleepClub_zalohacks_datamate/blob/f14edd345921e5d17874f5a361d0bb10b4b55ce1/src/nosleepclub_datamate/baseline_run.py)

Validator trong snapshot có quy định riêng về việc bỏ trường `answer` cho các kiểu đặc biệt. Cần đối chiếu lại định dạng BTC và serializer/evaluator của workspace trước khi áp dụng. Chỉ tái sử dụng ý tưởng kiểm tra hợp đồng, không lấy điểm số hoặc giả định định dạng của repo làm chuẩn mặc định.

### theAbyssOfTime2004/DataMate

Commit `559bc0047093ed744b708d7f2784bdc5194b6f89`, ngày 07/11/2026. Tham khảo tách `mapping`, `etl`, `query/plan`, `rules`, `parse`, cùng kiểm tra mapping trước build và cache có model/code digest. Áp dụng validation mapping và phân tách lập kế hoạch/thực thi vào P2–P4. [Validation](https://github.com/theAbyssOfTime2004/DataMate/blob/559bc0047093ed744b708d7f2784bdc5194b6f89/src/datamate/mapping/validate.py) · [Mapping cache](https://github.com/theAbyssOfTime2004/DataMate/blob/559bc0047093ed744b708d7f2784bdc5194b6f89/src/datamate/mapping/cache.py)

Các ngưỡng parse/join như 0,95 và 0,9 chỉ là cấu hình của snapshot. Với dữ liệu tiền hoặc quan hệ làm tăng số dòng, cần phân loại lỗi và kiểm tra bất biến cụ thể. Cache dùng file tạm tên cố định cần điều chỉnh nếu nhiều worker cùng ghi. Chưa thấy LICENSE ở root trong snapshot, nên plan chỉ tham khảo thiết kế và ghi nguồn.

### 25520969-netizen/Datamate

Commit `c3faf0e8f4a659f7da78f21cbdf71dc9e9bf2feb`, ngày 07/11/2026. Tham khảo tách date resolver, rule engine, store và sandbox, cùng feedback lỗi cho model sửa code. Áp dụng sửa lỗi có giới hạn và context thời gian/rulebook rõ ràng. [Agent baseline](https://github.com/25520969-netizen/Datamate/blob/c3faf0e8f4a659f7da78f21cbdf71dc9e9bf2feb/model/baseline.py) · [Sandbox](https://github.com/25520969-netizen/Datamate/blob/c3faf0e8f4a659f7da78f21cbdf71dc9e9bf2feb/src/sandbox.py)

Consensus nhiều ứng viên, trọng tài và viết lại câu hỏi là các thử nghiệm tùy chọn sau baseline, cần đo PA và latency. Sandbox hạn chế builtins/import chưa đủ để kết luận cô lập an toàn. Giữ giới hạn ở cấp process/container và đường dữ liệu read-only. Chưa thấy LICENSE ở root trong snapshot, nên plan chỉ tham khảo thiết kế và ghi nguồn.

### baond12/zalo-ai-challenge-2026-datamate

Commit `e652259fafe10dd127e9e67e457c8a2beb4cfeea`, ngày 26/10/2026. Tham khảo `SplitContext`/`BusinessContext`, input-only loading và cách nhóm schema để chia bộ đánh giá. Áp dụng hợp đồng input và manifest nhóm shop trước benchmark. [Contracts](https://github.com/baond12/zalo-ai-challenge-2026-datamate/blob/e652259fafe10dd127e9e67e457c8a2beb4cfeea/src/datamate/contracts.py) · [Build splits](https://github.com/baond12/zalo-ai-challenge-2026-datamate/blob/e652259fafe10dd127e9e67e457c8a2beb4cfeea/scripts/build_splits.py)

Script split có annotation và target shop cố định phục vụ đánh giá. Các phần này phải ở đường evaluation và không điều khiển inference. Đây là scaffold/harness tham khảo, chưa phải bằng chứng agent trả lời tốt. Chưa thấy LICENSE ở root trong snapshot, nên plan chỉ tham khảo thiết kế và ghi nguồn.

Khi triển khai, nếu lấy mã có license cho phép thì giữ attribution và điều khoản tương ứng. Việc chưa thấy LICENSE ở root chưa xác nhận toàn bộ repo không có điều khoản riêng, cần kiểm tra file cụ thể trước khi sao chép. README của repo tham khảo cũng không thay thế luật cuộc thi hay kết quả benchmark của workspace.

## 10. Các bước refactor kiến trúc gắn với P0–P5

1. **P0, kiểm kê hợp đồng.** Chốt test suite và đường import hiện tại, CLI, tool names/arguments/results, cache, checkpoint, provider lifecycle và log. Ghi phiên bản code/model/cấu hình trong run manifest. Bổ sung kiểm tra inference không đọc reference answers.
2. **P1, tách bộ đọc.** Di chuyển loader và schema profiling theo trách nhiệm, giữ facade, rồi sửa lỗi bảo toàn dữ liệu bằng các ca hồi quy đã nêu. Tách commit đổi cấu trúc khỏi commit thay đổi nghiệp vụ để dễ đối chiếu.
3. **P2, hợp đồng kiểu và mapping.** Thêm cấu trúc được caller sử dụng, parser chung, cache validation và column_mapping. Kiểm tra cả dữ liệu tạo trước phiên bản mới, quyết định migration hoặc rebuild rõ ràng.
4. **P3, tách engine và tools.** Tách base query/filter/metric khỏi các tool. Registry dùng callable hoặc object tùy nhu cầu state. Chạy differential test input-output qua entry point cũ và mới. Tổng quát hóa quy tắc cùng các kiểm chứng mapping/quan hệ.
5. **P4, agent và provider.** Tách prompt/schema, dùng registry làm nguồn tài liệu tool, bảo toàn hai chế độ tools/code, thêm budget chung cho repair/fallback và tái sử dụng provider protocol. Tích hợp pipeline chung sau khi các hợp đồng ổn định.
6. **P5, đóng gói và tài liệu.** Cập nhật README, viết `docs/tools_reference.md` từ schema đăng ký và `docs/pipeline_architecture.md` mô tả luồng đã triển khai. Chạy CLI, tests, cold/warm cache, checkpoint resume, benchmark và Docker offline. Chỉ dọn facade khi toàn bộ caller đã chuyển và kiểm tra import/package hoàn tất.

Mỗi bước bàn giao diff có phạm vi rõ, lệnh kiểm tra đã chạy và những thay đổi kết quả được giải thích. Điểm PA phải được đo trước khi kết luận kỹ thuật tham khảo cải thiện agent. Các thử nghiệm consensus, fuzzy candidate retrieval và sharding chỉ được bật mặc định khi có bằng chứng đáp ứng ngân sách và chất lượng.
