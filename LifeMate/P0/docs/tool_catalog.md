# Danh mục công cụ chi tiết (Tool Catalog)

> Bảng tổng hợp toàn bộ 181 tools thực tế trích xuất từ `train_tools_catalog.json` và `public_test_tools_catalog.json`.

| Tool Name | App | App Name (VI) | Kind | Splits | Description | Required Parameters | Optional Parameters |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| `alarm.create` | `alarm` | Báo thức | `write` | train, public | Tạo báo thức | `time` | `label, repeat` |
| `alarm.delete` | `alarm` | Báo thức | `write` | train, public | Xoá báo thức | `alarm_id` | `-` |
| `alarm.list` | `alarm` | Báo thức | `read` | train, public | Danh sách báo thức | `-` | `-` |
| `alarm.update` | `alarm` | Báo thức | `write` | train, public | Sửa giờ/nhãn báo thức | `alarm_id` | `time, label, enabled` |
| `appliances.list` | `appliances` | Thiết bị gia dụng | `read` | train | Danh sách thiết bị và chu trình khả dụng | `-` | `type` |
| `appliances.start_cycle` | `appliances` | Thiết bị gia dụng | `write` | train | Chạy chu trình | `appliance_id, cycle` | `delay_minutes` |
| `appliances.stop` | `appliances` | Thiết bị gia dụng | `write` | train | Dừng thiết bị | `appliance_id` | `-` |
| `banking.get_balance` | `banking` | Ngân hàng | `read` | train, public | Số dư các tài khoản | `-` | `-` |
| `banking.list_beneficiaries` | `banking` | Ngân hàng | `read` | train, public | Người thụ hưởng đã lưu | `-` | `-` |
| `banking.list_transactions` | `banking` | Ngân hàng | `read` | train, public | Giao dịch gần đây | `-` | `account_id, limit` |
| `banking.open_savings` | `banking` | Ngân hàng | `write` | train, public | Gửi tiết kiệm | `from_account_id, amount, term_months` | `-` |
| `banking.transfer` | `banking` | Ngân hàng | `write` | train, public | Chuyển tiền cho người thụ hưởng | `from_account_id, beneficiary_id, amount` | `note` |
| `bike_rental.find_bikes` | `bike_rental` | Thuê xe đạp | `read` | train | Xe đạp tại các trạm, lọc theo trạm/khu vực | `-` | `near` |
| `bike_rental.reserve` | `bike_rental` | Thuê xe đạp | `write` | train | Giữ/thuê một xe đạp còn trống | `bike_id` | `-` |
| `bill_payment.list_bills` | `bill_payment` | Thanh toán hoá đơn | `read` | train, public | Hoá đơn chưa thanh toán | `-` | `type` |
| `bill_payment.pay` | `bill_payment` | Thanh toán hoá đơn | `write` | train, public | Thanh toán hoá đơn | `bill_id, source` | `-` |
| `bill_payment.schedule_autopay` | `bill_payment` | Thanh toán hoá đơn | `write` | train, public | Bật tự động thanh toán | `type, enabled` | `-` |
| `calculator.calculate` | `calculator` | Máy tính & quy đổi | `read` | train | Tính biểu thức | `expression` | `-` |
| `calculator.convert_unit` | `calculator` | Máy tính & quy đổi | `read` | train | Quy đổi đơn vị | `value, from_unit, to_unit` | `-` |
| `calendar.cancel_event` | `calendar` | Lịch | `write` | train, public | Huỷ sự kiện | `event_id` | `-` |
| `calendar.create_event` | `calendar` | Lịch | `write` | train, public | Tạo sự kiện | `title, start` | `end, location, attendees` |
| `calendar.list_events` | `calendar` | Lịch | `read` | train, public | Danh sách sự kiện, lọc được theo khoảng ngày | `-` | `date_from, date_to` |
| `calendar.update_event` | `calendar` | Lịch | `write` | train, public | Sửa sự kiện | `event_id` | `title, start, end, location` |
| `chat_ott.call` | `chat_ott` | Nhắn tin OTT | `write` | train, public | Gọi thoại/video qua OTT | `chat_id` | `video` |
| `chat_ott.list_chats` | `chat_ott` | Nhắn tin OTT | `read` | train, public | Danh sách cuộc trò chuyện/nhóm | `-` | `-` |
| `chat_ott.read_chat` | `chat_ott` | Nhắn tin OTT | `read` | train, public | Đọc tin gần đây trong cuộc trò chuyện | `chat_id` | `limit` |
| `chat_ott.send_location` | `chat_ott` | Nhắn tin OTT | `write` | train, public | Gửi vị trí hiện tại | `chat_id` | `-` |
| `chat_ott.send_message` | `chat_ott` | Nhắn tin OTT | `write` | train, public | Gửi tin vào cuộc trò chuyện | `chat_id, content` | `-` |
| `contacts.get` | `contacts` | Danh bạ | `read` | train, public | Chi tiết liên hệ | `contact_id` | `-` |
| `contacts.search` | `contacts` | Danh bạ | `read` | train, public | Tìm liên hệ theo tên, quan hệ hoặc số điện thoại; so chuỗi con, không phân biệt hoa thường và dấu; không truyền query thì trả cả danh bạ | `-` | `query` |
| `contacts.update` | `contacts` | Danh bạ | `write` | train, public | Sửa số/email liên hệ | `contact_id` | `phone, email` |
| `door_lock.grant_guest_code` | `door_lock` | Khoá cửa thông minh | `write` | train | Tạo mã mở cửa tạm cho khách | `lock_id, valid_until` | `label` |
| `door_lock.list_locks` | `door_lock` | Khoá cửa thông minh | `read` | train | Danh sách khoá và trạng thái | `-` | `-` |
| `door_lock.set_lock` | `door_lock` | Khoá cửa thông minh | `write` | train | Khoá/mở khoá | `lock_id, locked` | `-` |
| `ecommerce.add_to_cart` | `ecommerce` | Mua sắm online | `write` | public | Thêm vào giỏ | `product_id, quantity` | `-` |
| `ecommerce.cancel_order` | `ecommerce` | Mua sắm online | `write` | public | Huỷ đơn chưa giao | `order_id` | `-` |
| `ecommerce.checkout` | `ecommerce` | Mua sắm online | `write` | public | Đặt hàng toàn bộ giỏ (giỏ được làm trống); payment mặc định cod | `-` | `address, payment` |
| `ecommerce.order_status` | `ecommerce` | Mua sắm online | `read` | public | Trạng thái đơn hàng (không truyền order_id: mọi đơn gần đây) | `-` | `order_id` |
| `ecommerce.request_return` | `ecommerce` | Mua sắm online | `write` | public | Tạo yêu cầu trả hàng/hoàn tiền cho đơn đã giao | `order_id, reason` | `-` |
| `ecommerce.search` | `ecommerce` | Mua sắm online | `read` | public | Tìm sản phẩm trên sàn | `query` | `max_price` |
| `email.archive` | `email` | Email | `write` | train, public | Lưu trữ/xoá email | `email_id, action` | `-` |
| `email.create_draft` | `email` | Email | `write` | train, public | Soạn và lưu email nháp, chưa gửi | `to, subject, body` | `cc` |
| `email.list` | `email` | Email | `read` | train, public | Danh sách email, lọc được theo chưa đọc | `-` | `unread_only` |
| `email.read` | `email` | Email | `read` | train, public | Đọc nội dung email | `email_id` | `-` |
| `email.reply` | `email` | Email | `write` | train, public | Trả lời email | `email_id, body` | `-` |
| `email.send` | `email` | Email | `write` | train, public | Gửi email (lưu vào thư đã gửi) | `to, subject, body` | `cc` |
| `event_tickets.book` | `event_tickets` | Vé sự kiện | `write` | public | Đặt vé sự kiện | `event_id, quantity` | `-` |
| `event_tickets.search` | `event_tickets` | Vé sự kiện | `read` | public | Tìm sự kiện theo tên, loại hoặc địa điểm; bỏ trống query để liệt kê tất cả | `-` | `query` |
| `ewallet.get_balance` | `ewallet` | Ví điện tử | `read` | train, public | Số dư ví | `-` | `-` |
| `ewallet.pay_qr` | `ewallet` | Ví điện tử | `write` | train, public | Thanh toán QR của một quán/merchant bằng ví; merchant_id lấy từ food_delivery.list_restaurants (trường merchant_id của quán) | `merchant_id, amount` | `-` |
| `ewallet.topup_mobile` | `ewallet` | Ví điện tử | `write` | train, public | Nạp tiền điện thoại | `phone, amount` | `-` |
| `ewallet.transfer` | `ewallet` | Ví điện tử | `write` | train, public | Chuyển tiền ví tới liên hệ hoặc số điện thoại. Bắt buộc một trong: contact_id hoặc phone; bắt buộc: amount | `amount` | `contact_id, phone, note` |
| `exchange_rate.convert` | `exchange_rate` | Tỷ giá | `read` | train | Quy đổi số tiền | `amount, from_currency, to_currency` | `-` |
| `exchange_rate.get_rate` | `exchange_rate` | Tỷ giá | `read` | train | Tỷ giá cặp tiền | `from_currency, to_currency` | `-` |
| `fitness.get_activity` | `fitness` | Sức khoẻ & vận động | `read` | train | Số bước/calo theo ngày (bỏ trống: ngày gần nhất) | `-` | `date` |
| `fitness.log_workout` | `fitness` | Sức khoẻ & vận động | `write` | train | Ghi buổi tập | `type, minutes` | `time` |
| `fitness.set_goal` | `fitness` | Sức khoẻ & vận động | `write` | train | Đặt mục tiêu bước/ngày | `steps` | `-` |
| `flights.book` | `flights` | Vé máy bay | `write` | train, public | Đặt vé | `flight_id, passengers` | `seat_class` |
| `flights.cancel` | `flights` | Vé máy bay | `write` | train, public | Huỷ vé | `booking_id` | `-` |
| `flights.check_in` | `flights` | Vé máy bay | `write` | train, public | Làm thủ tục online | `booking_id` | `-` |
| `flights.my_bookings` | `flights` | Vé máy bay | `read` | train, public | Vé đã đặt | `-` | `-` |
| `flights.search` | `flights` | Vé máy bay | `read` | train, public | Tìm chuyến bay theo điểm đi, điểm đến và ngày | `origin, destination, date` | `passengers` |
| `food_delivery.cancel_order` | `food_delivery` | Đặt đồ ăn | `write` | train, public | Huỷ đơn đang chờ | `order_id` | `-` |
| `food_delivery.get_menu` | `food_delivery` | Đặt đồ ăn | `read` | train, public | Thực đơn quán | `restaurant_id` | `-` |
| `food_delivery.list_restaurants` | `food_delivery` | Đặt đồ ăn | `read` | train, public | Danh sách quán giao tận nơi quanh đây (tên, nhóm món, đánh giá) | `-` | `-` |
| `food_delivery.order_history` | `food_delivery` | Đặt đồ ăn | `read` | train, public | Đơn đã đặt gần đây | `-` | `limit` |
| `food_delivery.place_order` | `food_delivery` | Đặt đồ ăn | `write` | train, public | Đặt đơn | `restaurant_id, items` | `address, payment` |
| `fuel_price.get_price` | `fuel_price` | Giá xăng dầu | `read` | train, public | Giá theo loại nhiên liệu | `-` | `type` |
| `gold_price.get_price` | `gold_price` | Giá vàng | `read` | train, public | Giá mua/bán theo loại | `-` | `type` |
| `grocery.add_to_cart` | `grocery` | Đi chợ online | `write` | public | Thêm vào giỏ | `product_id, quantity` | `-` |
| `grocery.checkout` | `grocery` | Đi chợ online | `write` | public | Đặt hàng toàn bộ giỏ hiện tại (giỏ được làm trống) | `-` | `address, delivery_time` |
| `grocery.search` | `grocery` | Đi chợ online | `read` | public | Tìm sản phẩm đi chợ theo tên hoặc loại (sữa, trứng, rau...) | `query` | `-` |
| `habit_tracker.list_habits` | `habit_tracker` | Thói quen | `read` | public | Danh sách thói quen và chuỗi ngày liên tiếp (streak) | `-` | `-` |
| `habit_tracker.log` | `habit_tracker` | Thói quen | `write` | public | Đánh dấu đã thực hiện thói quen trong một ngày | `date, habit_id` | `-` |
| `home_automation.create_rule` | `home_automation` | Tự động hoá nhà | `write` | train | Tạo quy tắc bật/tắt một thiết bị vào giờ cố định mỗi ngày | `device_id, action, time` | `title` |
| `home_automation.delete_rule` | `home_automation` | Tự động hoá nhà | `write` | train | Xoá quy tắc | `rule_id` | `-` |
| `home_automation.list_rules` | `home_automation` | Tự động hoá nhà | `read` | train | Danh sách quy tắc tự động | `-` | `-` |
| `home_energy.get_usage` | `home_energy` | Điện năng | `read` | train | Điện tiêu thụ (kWh, tiền) hôm nay, 7 ngày gần nhất (kèm từng ngày) hoặc từ đầu tháng | `period` | `-` |
| `home_energy.set_alert` | `home_energy` | Điện năng | `write` | train | Đặt ngưỡng cảnh báo kWh/tháng | `threshold_kwh` | `-` |
| `home_security.acknowledge_alert` | `home_security` | An ninh nhà | `write` | train | Đánh dấu đã xem cảnh báo | `alert_id` | `-` |
| `home_security.arm` | `home_security` | An ninh nhà | `write` | train | Bật/tắt chế độ bảo vệ | `mode` | `-` |
| `home_security.get_camera` | `home_security` | An ninh nhà | `read` | train | Xem trạng thái camera theo vị trí | `-` | `location` |
| `home_security.list_alerts` | `home_security` | An ninh nhà | `read` | train | Xem cảnh báo gần đây | `-` | `since` |
| `household_chores.assign` | `household_chores` | Việc nhà | `write` | train | Giao một việc nhà cho một thành viên | `assignee, chore_id` | `-` |
| `household_chores.list_chores` | `household_chores` | Việc nhà | `read` | train | Danh sách việc nhà, người phụ trách và các thành viên (members) | `-` | `-` |
| `learning.enroll` | `learning` | Học tập | `write` | train | Đăng ký theo học một khoá học | `course_id` | `-` |
| `learning.list_courses` | `learning` | Học tập | `read` | train | Khoá học đang theo và khoá học có thể đăng ký (enrolled) | `-` | `-` |
| `learning.log_progress` | `learning` | Học tập | `write` | train | Ghi tiến độ | `course_id, minutes` | `-` |
| `learning.schedule_lesson` | `learning` | Học tập | `write` | train | Đặt buổi học | `course_id, time` | `-` |
| `library.reserve` | `library` | Thư viện | `write` | train | Đặt giữ một cuốn sách (sách đang có thì giữ tại quầy, đang cho mượn thì xếp hàng chờ) | `book_id` | `-` |
| `library.search` | `library` | Thư viện | `read` | train | Tìm sách theo tên sách hoặc tác giả; không có query thì trả mọi sách | `-` | `query` |
| `lottery.check_ticket` | `lottery` | Xổ số | `read` | train | Dò vé số | `province, date, number` | `-` |
| `lottery.get_results` | `lottery` | Xổ số | `read` | train | Kết quả theo đài và ngày | `province` | `date` |
| `loyalty.get_points` | `loyalty` | Thẻ thành viên/ưu đãi | `read` | train | Điểm thành viên | `-` | `program` |
| `loyalty.list_vouchers` | `loyalty` | Thẻ thành viên/ưu đãi | `read` | train | Voucher đang có | `-` | `merchant` |
| `loyalty.redeem` | `loyalty` | Thẻ thành viên/ưu đãi | `write` | train | Đổi điểm lấy voucher | `program, reward_id` | `-` |
| `maps.get_route` | `maps` | Bản đồ | `read` | train, public | Chỉ đường và thời gian dự kiến | `origin, destination` | `mode` |
| `maps.save_place` | `maps` | Bản đồ | `write` | train, public | Lưu địa điểm yêu thích | `place_id, label` | `-` |
| `maps.search_place` | `maps` | Bản đồ | `read` | train, public | Tìm địa điểm theo từ khoá (khớp theo từ khoá: chỉ cần một từ của query có trong tên/loại/mô tả/địa chỉ), gần vị trí tuỳ chọn | `query` | `near` |
| `medication.add` | `medication` | Nhắc uống thuốc | `write` | train | Thêm nhắc thuốc | `name, times` | `days` |
| `medication.list` | `medication` | Nhắc uống thuốc | `read` | train | Lịch thuốc | `-` | `-` |
| `medication.log_taken` | `medication` | Nhắc uống thuốc | `write` | train | Ghi đã uống | `schedule_id` | `time` |
| `medication.remove` | `medication` | Nhắc uống thuốc | `write` | train | Xoá lịch thuốc | `schedule_id` | `-` |
| `music.add_to_playlist` | `music` | Nghe nhạc | `write` | train, public | Thêm bài vào playlist | `track_id, playlist_id` | `-` |
| `music.control` | `music` | Nghe nhạc | `write` | train, public | Tạm dừng/tiếp tục/chuyển bài/âm lượng | `action` | `volume` |
| `music.list_tracks` | `music` | Nghe nhạc | `read` | train, public | Thư viện bài hát và playlist | `-` | `-` |
| `music.play` | `music` | Nghe nhạc | `write` | train, public | Phát một bài hoặc một playlist. Bắt buộc một trong: track_id hoặc playlist_id | `-` | `track_id, playlist_id, device` |
| `news.headlines` | `news` | Tin tức | `read` | train | Tin nổi bật theo chủ đề | `-` | `topic` |
| `news.save` | `news` | Tin tức | `write` | train | Lưu bài để đọc sau | `article_id` | `-` |
| `news.search` | `news` | Tin tức | `read` | train | Tìm tin theo từ khoá (khớp theo từ khoá: chỉ cần một từ của query có trong tiêu đề/tóm tắt/nguồn/chủ đề) | `query` | `-` |
| `notes.append` | `notes` | Ghi chú | `write` | train, public | Thêm nội dung vào ghi chú | `note_id, content` | `-` |
| `notes.create` | `notes` | Ghi chú | `write` | train, public | Tạo ghi chú | `content` | `title` |
| `notes.list` | `notes` | Ghi chú | `read` | train, public | Danh sách ghi chú | `-` | `-` |
| `package_tracking.reschedule_delivery` | `package_tracking` | Theo dõi đơn/bưu kiện | `write` | train | Hẹn lại giờ giao | `tracking_id, time` | `-` |
| `package_tracking.schedule_pickup` | `package_tracking` | Theo dõi đơn/bưu kiện | `write` | train | Hẹn bưu tá đến lấy hàng gửi đi | `address, date` | `-` |
| `package_tracking.track` | `package_tracking` | Theo dõi đơn/bưu kiện | `read` | train | Trạng thái vận đơn (không truyền tracking_id: mọi kiện đang theo dõi) | `-` | `tracking_id` |
| `pantry.consume` | `pantry` | Tủ bếp | `write` | public | Ghi nhận đã dùng một lượng của một món (trừ vào số còn) | `item_id, quantity` | `-` |
| `pantry.list_items` | `pantry` | Tủ bếp | `read` | public | Danh sách đồ trong tủ bếp và số lượng còn | `-` | `-` |
| `parking.end_session` | `parking` | Đỗ xe | `write` | public | Kết thúc phiên đỗ | `session_id` | `-` |
| `parking.find` | `parking` | Đỗ xe | `read` | public | Bãi đỗ gần một địa điểm | `near` | `-` |
| `parking.list_sessions` | `parking` | Đỗ xe | `read` | public | Các phiên đỗ/chỗ đã đặt | `-` | `-` |
| `parking.reserve` | `parking` | Đỗ xe | `write` | public | Đặt chỗ | `lot_id, from_time, hours` | `-` |
| `phone.call` | `phone` | Gọi điện | `write` | train, public | Gọi thoại cho liên hệ hoặc số điện thoại. Bắt buộc một trong: contact_id hoặc phone_number | `-` | `contact_id, phone_number` |
| `phone.recent_calls` | `phone` | Gọi điện | `read` | train, public | Cuộc gọi gần đây/nhỡ | `-` | `missed_only` |
| `podcast_radio.play` | `podcast_radio` | Podcast & Radio | `write` | train | Phát một tập podcast hoặc một kênh radio. Bắt buộc một trong: episode_id hoặc station | `-` | `episode_id, station` |
| `podcast_radio.queue` | `podcast_radio` | Podcast & Radio | `write` | train | Thêm một tập podcast vào hàng đợi nghe sau | `episode_id` | `-` |
| `podcast_radio.search` | `podcast_radio` | Podcast & Radio | `read` | train | Tìm kênh/tập podcast, radio; trả về kênh, các tập của kênh và đài radio khớp; query "*" liệt kê tất cả | `query` | `-` |
| `podcast_radio.subscribe` | `podcast_radio` | Podcast & Radio | `write` | train | Theo dõi kênh | `show_id` | `-` |
| `public_transit.find_routes` | `public_transit` | Xe buýt/Metro | `read` | public | Tìm tuyến giữa hai điểm | `origin, destination` | `-` |
| `public_transit.next_departures` | `public_transit` | Xe buýt/Metro | `read` | public | Chuyến kế tiếp tại trạm | `stop` | `route` |
| `public_transit.topup_card` | `public_transit` | Xe buýt/Metro | `write` | public | Nạp thẻ đi xe | `amount` | `-` |
| `recipes.get` | `recipes` | Công thức nấu ăn | `read` | public | Chi tiết công thức: nguyên liệu và các bước | `recipe_id` | `-` |
| `recipes.save` | `recipes` | Công thức nấu ăn | `write` | public | Lưu công thức vào mục đã lưu | `recipe_id` | `-` |
| `recipes.search` | `recipes` | Công thức nấu ăn | `read` | public | Tìm công thức theo tên món hoặc nguyên liệu; servings quy đổi lượng nguyên liệu theo số người ăn | `query` | `servings` |
| `reminders.complete` | `reminders` | Nhắc việc | `write` | train, public | Đánh dấu xong | `reminder_id` | `-` |
| `reminders.create` | `reminders` | Nhắc việc | `write` | train, public | Tạo nhắc việc | `content, time` | `repeat` |
| `reminders.delete` | `reminders` | Nhắc việc | `write` | train, public | Xoá nhắc việc | `reminder_id` | `-` |
| `reminders.list` | `reminders` | Nhắc việc | `read` | train, public | Danh sách nhắc việc | `-` | `date` |
| `ride_hailing.book` | `ride_hailing` | Đặt xe | `write` | train, public | Đặt chuyến | `pickup, dropoff, vehicle` | `schedule_time, payment` |
| `ride_hailing.cancel` | `ride_hailing` | Đặt xe | `write` | train, public | Huỷ chuyến | `ride_id` | `-` |
| `ride_hailing.get_quotes` | `ride_hailing` | Đặt xe | `read` | train, public | Báo giá và thời gian đón | `pickup, dropoff` | `vehicle` |
| `ride_hailing.get_ride` | `ride_hailing` | Đặt xe | `read` | train, public | Trạng thái chuyến hiện tại | `-` | `ride_id` |
| `robot_vacuum.get_status` | `robot_vacuum` | Robot hút bụi | `read` | train | Pin, trạng thái, khu vực | `-` | `-` |
| `robot_vacuum.start` | `robot_vacuum` | Robot hút bụi | `write` | train | Bắt đầu dọn (toàn bộ nhà khi không truyền rooms, hoặc theo phòng) | `-` | `rooms, mode` |
| `robot_vacuum.stop` | `robot_vacuum` | Robot hút bụi | `write` | train | Dừng và về dock | `-` | `-` |
| `shopping_list.add` | `shopping_list` | Danh sách mua sắm | `write` | train, public | Thêm món | `name` | `quantity` |
| `shopping_list.check` | `shopping_list` | Danh sách mua sắm | `write` | train, public | Đánh dấu đã mua | `item_id` | `-` |
| `shopping_list.get` | `shopping_list` | Danh sách mua sắm | `read` | train, public | Xem danh sách | `-` | `-` |
| `shopping_list.remove` | `shopping_list` | Danh sách mua sắm | `write` | train, public | Xoá món | `item_id` | `-` |
| `smart_home.climate_set` | `smart_home` | Nhà thông minh | `write` | train, public | Đặt chế độ/nhiệt độ điều hoà | `device_id, mode` | `temperature` |
| `smart_home.fan_set` | `smart_home` | Nhà thông minh | `write` | train, public | Bật/tắt/chỉnh tốc độ quạt | `device_id` | `power, speed` |
| `smart_home.get_status` | `smart_home` | Nhà thông minh | `read` | train, public | Lấy thiết bị và trạng thái; lọc theo phòng/tầng/loại; không lọc thì trả về cả danh sách ngữ cảnh (scenes) đã lưu | `-` | `room, floor, type` |
| `smart_home.light_set` | `smart_home` | Nhà thông minh | `write` | train, public | Bật/tắt/chỉnh sáng đèn | `device_id` | `power, brightness, color` |
| `smart_home.scene_run` | `smart_home` | Nhà thông minh | `write` | train, public | Chạy ngữ cảnh đã đặt sẵn (đi ngủ, ra khỏi nhà...) | `scene_id` | `-` |
| `smart_home.switch_set` | `smart_home` | Nhà thông minh | `write` | train, public | Bật/tắt ổ cắm, rèm, TV thông minh | `device_id, power` | `-` |
| `sms.read_recent` | `sms` | Tin nhắn SMS | `read` | train, public | Tin nhắn gần đây | `-` | `contact_id, limit` |
| `sms.send` | `sms` | Tin nhắn SMS | `write` | train, public | Gửi SMS cho liên hệ hoặc số điện thoại. Bắt buộc một trong: contact_id hoặc phone_number; bắt buộc: content | `content` | `contact_id, phone_number` |
| `stocks.get_portfolio` | `stocks` | Chứng khoán | `read` | public | Danh mục đang nắm giữ | `-` | `-` |
| `stocks.get_quote` | `stocks` | Chứng khoán | `read` | public | Giá cổ phiếu/chỉ số | `symbol` | `-` |
| `stocks.place_order` | `stocks` | Chứng khoán | `write` | public | Đặt lệnh mua/bán | `symbol, side, quantity` | `price` |
| `stocks.set_price_alert` | `stocks` | Chứng khoán | `write` | public | Cảnh báo khi giá chạm ngưỡng | `symbol, price, direction` | `-` |
| `subscriptions.cancel` | `subscriptions` | Gói đăng ký | `write` | train | Huỷ một gói đăng ký | `subscription_id` | `-` |
| `subscriptions.list` | `subscriptions` | Gói đăng ký | `read` | train | Danh sách gói đăng ký: tên, giá, ngày gia hạn tiếp theo, trạng thái | `-` | `-` |
| `sys.ask_missing_info` | `sys` | Hệ thống | `meta` | train, public | Báo các tham số bắt buộc còn thiếu của một tool | `tool_name, params` | `-` |
| `tasks.add` | `tasks` | Việc cần làm | `write` | train, public | Thêm việc | `title` | `due, priority` |
| `tasks.complete` | `tasks` | Việc cần làm | `write` | train, public | Hoàn thành việc | `task_id` | `-` |
| `tasks.list` | `tasks` | Việc cần làm | `read` | train, public | Danh sách việc | `-` | `status` |
| `train_bus_tickets.book` | `train_bus_tickets` | Vé tàu/xe khách | `write` | public | Đặt vé | `trip_id, seats` | `-` |
| `train_bus_tickets.cancel` | `train_bus_tickets` | Vé tàu/xe khách | `write` | public | Huỷ vé | `booking_id` | `-` |
| `train_bus_tickets.my_bookings` | `train_bus_tickets` | Vé tàu/xe khách | `read` | public | Vé đã đặt | `-` | `-` |
| `train_bus_tickets.search` | `train_bus_tickets` | Vé tàu/xe khách | `read` | public | Tìm chuyến | `origin, destination, date` | `type` |
| `translator.translate` | `translator` | Dịch thuật | `read` | public | Dịch văn bản | `text, to_lang` | `from_lang` |
| `tv.control` | `tv` | Truyền hình | `write` | train, public | Bật/tắt/âm lượng TV | `action` | `volume` |
| `tv.guide` | `tv` | Truyền hình | `read` | train, public | Danh sách kênh đang có và lịch phát sóng (gọi trước khi chuyển kênh) | `-` | `channel, date` |
| `tv.record` | `tv` | Truyền hình | `write` | train, public | Đặt ghi hình chương trình | `program_id` | `-` |
| `tv.tune` | `tv` | Truyền hình | `write` | train, public | Chuyển kênh (tự bật TV nếu đang tắt); kênh phải có trong channels của tv.guide | `channel` | `-` |
| `video_meeting.create` | `video_meeting` | Họp trực tuyến | `write` | train | Tạo phòng họp | `title, start` | `attendees` |
| `video_meeting.join` | `video_meeting` | Họp trực tuyến | `write` | train | Tham gia cuộc họp | `meeting_id` | `-` |
| `video_meeting.list_meetings` | `video_meeting` | Họp trực tuyến | `read` | train | Cuộc họp sắp tới | `-` | `-` |
| `weather.get_current` | `weather` | Thời tiết | `read` | train, public | Thời tiết hiện tại | `-` | `location` |
| `weather.get_forecast` | `weather` | Thời tiết | `read` | train, public | Dự báo theo ngày | `date` | `location` |
