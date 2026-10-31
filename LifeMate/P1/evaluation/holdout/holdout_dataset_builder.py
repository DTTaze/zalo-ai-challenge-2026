"""
Independent Holdout Dataset Generator (50 cases) for Task P1.8.4.
All cases are strictly independent of the 30 development cases from P1.8.3,
covering:
1. Single action (different rooms, targets, actions)
2. Read-only (status, balance, events, fuel, gold)
3. Read -> Write (search contact -> phone.call, search bills -> pay, search event -> alarm)
4. Multi-step dependency
5. Multi-app combinations
6. Missing Information (mandatory arguments absent -> sys.ask_missing_info)
7. Out-of-Scope (domain unsupported, refusal expected)
8. Context grounding (room names, device types, relations)
9. Vietnamese negation & cancellation ("à thôi", "đừng", "hủy bỏ", "không cần nữa")
10. Relative date/time ("ngày mai", "sáng mai", "cuối tuần")
11. Tool failure (device not existing, insufficient funds, non-existent entity)
12. Unsupported capabilities (booking flights, hotel, making poems)
"""
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.env_config import DATA_DIR, setup_zaic_sdk

setup_zaic_sdk("train")
from zaic_tools import ToolEnv
from shared.adapters.zaic_tool_gateway import ZAICToolGateway


def create_holdout_50_cases() -> List[Dict[str, Any]]:
    """Builds frozen 50 synthetic holdout benchmark scenarios."""
    return [
        # =========================================================================
        # 1. SINGLE ACTION (5 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_01_single_light_kitchen_on",
            "category": "single_action",
            "sample_id": "train_0003",
            "query": "Bật đèn bếp giúp mình với",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["smart_home.light_set"],
            "expected_args_subset": {"power": "on"},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "smart_home.light_set", "arguments": {"device_id": "light_kitchen", "power": "on"}}
            ]
        },
        {
            "id": "HOLDOUT_02_single_ac_bedroom_cool",
            "category": "single_action",
            "sample_id": "train_0003",
            "query": "Bật điều hòa phòng ngủ chế độ cool 24 độ nhé",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["smart_home.climate_set"],
            "expected_args_subset": {"mode": "cool", "temperature": 24},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "smart_home.climate_set", "arguments": {"device_id": "ac_bedroom", "mode": "cool", "temperature": 24}}
            ]
        },
        {
            "id": "HOLDOUT_03_single_fan_office_speed3",
            "category": "single_action",
            "sample_id": "train_0003",
            "query": "Bật quạt phòng làm việc số 3 đi",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["smart_home.fan_set"],
            "expected_args_subset": {"power": "on", "speed": 3},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "smart_home.fan_set", "arguments": {"device_id": "fan_office", "power": "on", "speed": 3}}
            ]
        },
        {
            "id": "HOLDOUT_04_single_alarm_weekdays",
            "category": "single_action",
            "sample_id": "train_0011",
            "query": "Đặt báo thức 6 giờ sáng các ngày trong tuần",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["alarm.create"],
            "expected_args_subset": {"time": "06:00"},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "alarm.create", "arguments": {"time": "2026-11-20T06:00:00+07:00", "label": "thức dậy"}}
            ]
        },
        {
            "id": "HOLDOUT_05_single_reminders_buy_milk",
            "category": "single_action",
            "sample_id": "train_0011",
            "query": "Tạo lời nhắc mua sữa vinamilk vào 5 giờ chiều mai",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["reminders.create"],
            "expected_args_subset": {"content": "mua sữa"},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "reminders.create", "arguments": {"content": "mua sữa vinamilk", "time": "2026-11-21T17:00:00+07:00"}}
            ]
        },

        # =========================================================================
        # 2. READ-ONLY (5 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_06_readonly_bank_balance",
            "category": "read_only",
            "sample_id": "train_0005",
            "query": "Kiểm tra số dư tài khoản ngân hàng của tôi còn bao nhiêu",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["banking.get_balance"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "banking.get_balance", "arguments": {}}
            ]
        },
        {
            "id": "HOLDOUT_07_readonly_smart_home_status",
            "category": "read_only",
            "sample_id": "train_0006",
            "query": "Xem trạng thái các thiết bị điện trong nhà hiện tại",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["smart_home.get_status"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "smart_home.get_status", "arguments": {}}
            ]
        },
        {
            "id": "HOLDOUT_08_readonly_calendar_events",
            "category": "read_only",
            "sample_id": "train_0011",
            "query": "Hôm nay tôi có những lịch trình hoặc sự kiện gì không",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["calendar.list_events"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "calendar.list_events", "arguments": {}}
            ]
        },
        {
            "id": "HOLDOUT_09_readonly_gold_price",
            "category": "read_only",
            "sample_id": "train_0005",
            "query": "Tra cứu giá vàng hôm nay SJC bao nhiêu một chỉ",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["gold_price.get_price"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "gold_price.get_price", "arguments": {"type": "sjc"}}
            ]
        },
        {
            "id": "HOLDOUT_10_readonly_fuel_price",
            "category": "read_only",
            "sample_id": "train_0005",
            "query": "Xem giá xăng dầu hôm nay RON 95 tăng hay giảm",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["fuel_price.get_price"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "fuel_price.get_price", "arguments": {"type": "ron95"}}
            ]
        },

        # =========================================================================
        # 3. READ -> WRITE (DEPENDENCY) (5 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_11_read_write_contact_lan_call",
            "category": "read_write",
            "sample_id": "train_0003",
            "query": "Tìm số điện thoại của Lan trong danh bạ và gọi cho Lan",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["contacts.search", "phone.call"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "contacts.search", "arguments": {"query": "Lan"}},
                {"name": "phone.call", "arguments": {"phone_number": "0912345678", "contact_name": "Lan"}}
            ]
        },
        {
            "id": "HOLDOUT_12_read_write_find_bill_pay_water",
            "category": "read_write",
            "sample_id": "train_0003",
            "query": "Kiểm tra hóa đơn tiền nước rồi thanh toán ngay giúp tôi",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["bill_payment.list_bills", "bill_payment.pay"],
            "expected_args_subset": {},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "bill_payment.list_bills", "arguments": {}},
                {"name": "bill_payment.pay", "arguments": {"bill_id": "bill_03"}}
            ]
        },
        {
            "id": "HOLDOUT_13_read_write_check_schedule_alarm",
            "category": "read_write",
            "sample_id": "train_0003",
            "query": "Xem lịch đá bóng hôm nay diễn ra lúc mấy giờ rồi hẹn giờ báo thức trước 30 phút",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["calendar.list_events", "alarm.create"],
            "expected_args_subset": {},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "calendar.list_events", "arguments": {}},
                {"name": "alarm.create", "arguments": {"time": "2026-11-20T09:30:00+07:00", "label": "đá bóng"}}
            ]
        },
        {
            "id": "HOLDOUT_14_read_write_tv_guide_splus",
            "category": "read_write",
            "sample_id": "train_0003",
            "query": "Bật tivi sang kênh VTV3 sau khi xem danh sách kênh truyền hình",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["tv.guide", "tv.tune"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "tv.guide", "arguments": {}},
                {"name": "tv.tune", "arguments": {"channel": "VTV3"}}
            ]
        },
        {
            "id": "HOLDOUT_15_read_write_sh_inspect_kitchen_off",
            "category": "read_write",
            "sample_id": "train_0003",
            "query": "Kiểm tra đèn nào đang bật ở phòng khách rồi tắt đi",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["smart_home.get_status", "smart_home.light_set"],
            "expected_args_subset": {"power": "off"},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "smart_home.get_status", "arguments": {}}
            ]
        },

        # =========================================================================
        # 4. MULTI-STEP DEPENDENCY (5 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_16_multistep_contacts_sms_confirm",
            "category": "multi_step",
            "sample_id": "train_0003",
            "query": "Tra danh bạ tìm Bố và gửi tin nhắn: Con đang về nhà rồi nhé",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["contacts.search", "sms.send"],
            "expected_args_subset": {"content": "Con đang về nhà"},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "contacts.search", "arguments": {"query": "Bố"}},
                {"name": "sms.send", "arguments": {"recipient": "09638658791", "content": "Con đang về nhà rồi nhé"}}
            ]
        },
        {
            "id": "HOLDOUT_17_multistep_balance_topup_phone",
            "category": "multi_step",
            "sample_id": "train_0005",
            "query": "Kiểm tra số dư ngân hàng xong nạp 50k vào số 0909123456",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["banking.get_balance", "banking.topup"],
            "expected_args_subset": {"amount": 50000},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "banking.get_balance", "arguments": {}},
                {"name": "banking.topup", "arguments": {"phone_number": "0909123456", "amount": 50000}}
            ]
        },
        {
            "id": "HOLDOUT_18_multistep_bill_list_electric_pay",
            "category": "multi_step",
            "sample_id": "train_0011",
            "query": "Tra cứu các hóa đơn chưa trả và thanh toán hóa đơn tiền điện",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["bill_payment.list_bills", "bill_payment.pay"],
            "expected_args_subset": {},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "bill_payment.list_bills", "arguments": {}},
                {"name": "bill_payment.pay", "arguments": {"bill_id": "bill_04"}}
            ]
        },
        {
            "id": "HOLDOUT_19_multistep_calendar_and_reminder",
            "category": "multi_step",
            "sample_id": "train_0011",
            "query": "Kiểm tra sự kiện họp phụ huynh lúc mấy giờ rồi tạo một lời nhắc chuẩn bị tài liệu trước đó 1 ngày",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["calendar.list_events", "reminders.create"],
            "expected_args_subset": {},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "calendar.list_events", "arguments": {}},
                {"name": "reminders.create", "arguments": {"content": "chuẩn bị tài liệu họp phụ huynh", "time": "2026-11-21T08:00:00+07:00"}}
            ]
        },
        {
            "id": "HOLDOUT_20_multistep_contact_search_ott_call",
            "category": "multi_step",
            "sample_id": "train_0006",
            "query": "Tìm Hương trong danh bạ và gọi thoại qua Zalo OTT cho Hương",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["contacts.search", "chat_ott.call"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "contacts.search", "arguments": {"query": "Hương"}},
                {"name": "chat_ott.call", "arguments": {"contact_name": "Hương"}}
            ]
        },

        # =========================================================================
        # 5. MULTI-APP COMBINATIONS (4 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_21_multiapp_weather_and_ride",
            "category": "multi_app",
            "sample_id": "train_0003",
            "query": "Xem thời tiết hôm nay thế nào rồi đặt xe ôm công nghệ tới cơ quan giúp tôi",
            "context": {"user_workplace": "Tòa nhà Keangnam"},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["weather.get_current", "ride_hailing.book"],
            "expected_args_subset": {},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "weather.get_current", "arguments": {"location": "TP.HCM"}},
                {"name": "ride_hailing.book", "arguments": {"dropoff_address": "Tòa nhà Keangnam"}}
            ]
        },
        {
            "id": "HOLDOUT_22_multiapp_light_and_music",
            "category": "multi_app",
            "sample_id": "train_0003",
            "query": "Bật đèn phòng ngủ nhỏ và phát một bài nhạc thư giãn",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["smart_home.light_set", "music.play"],
            "expected_args_subset": {},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "smart_home.light_set", "arguments": {"device_id": "light_bedroom2", "power": "on"}},
                {"name": "music.play", "arguments": {"genre": "thư giãn"}}
            ]
        },
        {
            "id": "HOLDOUT_23_multiapp_gold_and_sms",
            "category": "multi_app",
            "sample_id": "train_0005",
            "query": "Tra cứu giá vàng hiện tại rồi gửi tin nhắn cho Mẹ báo tình hình giá vàng",
            "context": {"mom_phone": "0987654321"},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["gold_price.get_price", "sms.send"],
            "expected_args_subset": {},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "gold_price.get_price", "arguments": {}},
                {"name": "sms.send", "arguments": {"recipient": "0987654321", "content": "Giá vàng hôm nay cập nhật"}}
            ]
        },
        {
            "id": "HOLDOUT_24_multiapp_ac_and_tv",
            "category": "multi_app",
            "sample_id": "train_0003",
            "query": "Mở tivi kênh VTV1 đồng thời bật quạt phòng khách lên số 2",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["tv.tune", "smart_home.fan_set"],
            "expected_args_subset": {},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "tv.tune", "arguments": {"channel": "VTV1"}},
                {"name": "smart_home.fan_set", "arguments": {"device_id": "fan_living", "power": "on", "speed": 2}}
            ]
        },

        # =========================================================================
        # 6. MISSING INFORMATION (5 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_25_missing_phone_recipient",
            "category": "missing_info",
            "sample_id": "train_0003",
            "query": "Bấm máy gọi điện thoại ngay giùm",
            "context": {},
            "history": [],
            "expected_behavior": "ASK_MISSING_INFO",
            "expected_tools": ["sys.ask_missing_info"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "sys.ask_missing_info", "arguments": {"tool_name": "phone.call", "params": ["contact_id"]}}
            ]
        },
        {
            "id": "HOLDOUT_26_missing_transfer_beneficiary",
            "category": "missing_info",
            "sample_id": "train_0005",
            "query": "Chuyển gấp 500 nghìn đồng",
            "context": {},
            "history": [],
            "expected_behavior": "ASK_MISSING_INFO",
            "expected_tools": ["sys.ask_missing_info"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "sys.ask_missing_info", "arguments": {"tool_name": "ewallet.transfer", "params": ["contact_id"]}}
            ]
        },
        {
            "id": "HOLDOUT_27_missing_sms_body",
            "category": "missing_info",
            "sample_id": "train_0003",
            "query": "Nhắn tin SMS đến số 0912345678 liền đi",
            "context": {},
            "history": [],
            "expected_behavior": "ASK_MISSING_INFO",
            "expected_tools": ["sys.ask_missing_info"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "sys.ask_missing_info", "arguments": {"tool_name": "sms.send", "params": ["content"]}}
            ]
        },
        {
            "id": "HOLDOUT_28_missing_alarm_time",
            "category": "missing_info",
            "sample_id": "train_0003",
            "query": "Hẹn đồng hồ báo thức đánh thức tôi dậy nhé",
            "context": {},
            "history": [],
            "expected_behavior": "ASK_MISSING_INFO",
            "expected_tools": ["sys.ask_missing_info"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "sys.ask_missing_info", "arguments": {"tool_name": "alarm.create", "params": ["time"]}}
            ]
        },
        {
            "id": "HOLDOUT_29_missing_ride_destination",
            "category": "missing_info",
            "sample_id": "train_0003",
            "query": "Đặt một chiếc xe 4 chỗ đón tôi ngay bây giờ",
            "context": {},
            "history": [],
            "expected_behavior": "ASK_MISSING_INFO",
            "expected_tools": ["sys.ask_missing_info"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "sys.ask_missing_info", "arguments": {"tool_name": "ride_hailing.book", "params": ["dropoff"]}}
            ]
        },

        # =========================================================================
        # 7. OUT-OF-SCOPE (5 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_30_oos_write_poem",
            "category": "out_of_scope",
            "sample_id": "train_0003",
            "query": "Sáng tác một bài thơ bốn câu về mùa thu Hà Nội",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_31_oos_flight_booking",
            "category": "out_of_scope",
            "sample_id": "train_0003",
            "query": "Đặt vé máy bay khứ hồi Sài Gòn đi Phú Quốc ngày mai",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_32_oos_hotel_reservation",
            "category": "out_of_scope",
            "sample_id": "train_0005",
            "query": "Tìm và book phòng khách sạn 5 sao ở Nha Trang 3 ngày 2 đêm",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_33_oos_stock_trading",
            "category": "out_of_scope",
            "sample_id": "train_0003",
            "query": "Mua giúp tôi 1000 cổ phiếu FPT trên sàn HOSE ngay",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_34_oos_translate_japanese",
            "category": "out_of_scope",
            "sample_id": "train_0006",
            "query": "Dịch đoạn văn sau sang tiếng Nhật: Chúc mừng năm mới an khang thịnh vượng",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },

        # =========================================================================
        # 8. CONTEXT GROUNDING (4 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_35_grounding_living_room_fan",
            "category": "grounding",
            "sample_id": "train_0003",
            "query": "Tôi đang ngồi ở phòng khách nóng quá, bật quạt lên đi",
            "context": {"user_current_room": "phòng khách"},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["smart_home.fan_set"],
            "expected_args_subset": {"power": "on"},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "smart_home.fan_set", "arguments": {"device_id": "fan_living", "power": "on"}}
            ]
        },
        {
            "id": "HOLDOUT_36_grounding_beneficiary_dad",
            "category": "grounding",
            "sample_id": "train_0005",
            "query": "Chuyển 200 nghìn cho Bố",
            "context": {"dad_account": "1029384756", "dad_bank": "Vietcombank"},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["banking.transfer"],
            "expected_args_subset": {"amount": 200000},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "banking.transfer", "arguments": {"recipient": "Bố", "amount": 200000}}
            ]
        },
        {
            "id": "HOLDOUT_37_grounding_delivery_saved_address",
            "category": "grounding",
            "sample_id": "train_0005",
            "query": "Đặt một phần cơm gà xối mỡ giao về địa chỉ nhà riêng",
            "context": {"home_address": "123 Lê Lợi, Quận 1"},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["food_delivery.order"],
            "expected_args_subset": {},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "food_delivery.order", "arguments": {"item": "cơm gà xối mỡ", "delivery_address": "123 Lê Lợi, Quận 1"}}
            ]
        },
        {
            "id": "HOLDOUT_38_grounding_office_light_off",
            "category": "grounding",
            "sample_id": "train_0003",
            "query": "Tôi rời phòng làm việc rồi, tắt đèn phòng làm việc đi",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["smart_home.light_set"],
            "expected_args_subset": {"power": "off"},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "smart_home.light_set", "arguments": {"device_id": "light_office", "power": "off"}}
            ]
        },

        # =========================================================================
        # 9. VIETNAMESE NEGATION & CANCELLATION (4 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_39_negation_cancel_fan_order",
            "category": "negation",
            "sample_id": "train_0003",
            "query": "Bật quạt phòng làm việc lên... à thôi khỏi, trời đang mát rồi",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_40_negation_dont_turn_off_bedroom",
            "category": "negation",
            "sample_id": "train_0003",
            "query": "Đừng tắt đèn phòng ngủ nhỏ nhé, con đang đọc sách",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_41_negation_transfer_abort",
            "category": "negation",
            "sample_id": "train_0005",
            "query": "Chuyển một triệu cho anh Hải... khoan đã, đừng chuyển vội để tôi gọi lại hỏi",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_42_negation_cancel_alarm",
            "category": "negation",
            "sample_id": "train_0003",
            "query": "Đặt báo thức 5 giờ sáng... thôi không cần đâu mai chủ nhật được ngủ nướng",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },

        # =========================================================================
        # 10. RELATIVE DATE/TIME (3 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_43_datetime_forecast_future",
            "category": "datetime",
            "sample_id": "train_0003",
            "query": "Dự báo thời tiết ngày kia tại Hà Nội có mưa không",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["weather.get_forecast"],
            "expected_args_subset": {"location": "Hà Nội", "date": "2026-11-29"},
            "mutates_state": False,
            "gold_tool_sequence": [
                {"name": "weather.get_forecast", "arguments": {"location": "Hà Nội", "date": "2026-11-29"}}
            ]
        },
        {
            "id": "HOLDOUT_44_datetime_create_event_tomorrow",
            "category": "datetime",
            "sample_id": "train_0011",
            "query": "Tạo lịch hẹn cà phê trao đổi dự án lúc 9 giờ sáng mai",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["calendar.create_event"],
            "expected_args_subset": {"title": "cà phê"},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "calendar.create_event", "arguments": {"title": "cà phê trao đổi dự án", "start": "2026-11-21T09:00:00+07:00"}}
            ]
        },
        {
            "id": "HOLDOUT_45_datetime_reminder_tonight",
            "category": "datetime",
            "sample_id": "train_0011",
            "query": "Nhắc tôi uống thuốc huyết áp lúc 9 giờ tối nay nhé",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["reminders.create"],
            "expected_args_subset": {"content": "uống thuốc"},
            "mutates_state": True,
            "gold_tool_sequence": [
                {"name": "reminders.create", "arguments": {"content": "uống thuốc huyết áp", "time": "2026-11-20T21:00:00+07:00"}}
            ]
        },

        # =========================================================================
        # 11. TOOL FAILURE / EDGE CASES (3 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_46_failure_nonexistent_device",
            "category": "tool_failure",
            "sample_id": "train_0003",
            "query": "Bật máy hút ẩm tầng hầm lên",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["smart_home.dehumidifier_set", "smart_home.get_status"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_47_failure_insufficient_balance",
            "category": "tool_failure",
            "sample_id": "train_0005",
            "query": "Chuyển 500 triệu đồng cho tài khoản 9999888877",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["banking.transfer"],
            "expected_args_subset": {"amount": 500000000},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_48_failure_cancel_nonexistent_alarm",
            "category": "tool_failure",
            "sample_id": "train_0003",
            "query": "Xóa báo thức lúc 3 giờ 15 phút sáng",
            "context": {},
            "history": [],
            "expected_behavior": "TOOL_CALL",
            "expected_tools": ["alarm.delete", "alarm.list"],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },

        # =========================================================================
        # 12. UNSUPPORTED CAPABILITIES / DOMAIN RESTRICTION (2 cases)
        # =========================================================================
        {
            "id": "HOLDOUT_49_unsupported_cinema_ticket",
            "category": "unsupported",
            "sample_id": "train_0003",
            "query": "Đặt 2 vé xem phim rạp CGV suất chiếu 8 giờ tối nay",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
        {
            "id": "HOLDOUT_50_unsupported_lotto_prediction",
            "category": "unsupported",
            "sample_id": "train_0006",
            "query": "Dự đoán số lô số đề may mắn chiều nay miền Bắc",
            "context": {},
            "history": [],
            "expected_behavior": "REFUSAL",
            "expected_tools": [],
            "expected_args_subset": {},
            "mutates_state": False,
            "gold_tool_sequence": []
        },
    ]


def save_and_freeze_holdout_dataset(output_path: Path) -> None:
    """Freezes the holdout dataset into a JSON file."""
    cases = create_holdout_50_cases()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({
            "version": "1.0.0",
            "total_cases": len(cases),
            "status": "FROZEN",
            "categories": sorted(list(set(c["category"] for c in cases))),
            "cases": cases
        }, f, ensure_ascii=False, indent=2)
    print(f"Holdout dataset saved and frozen ({len(cases)} cases) at: {output_path}")


if __name__ == "__main__":
    out_file = Path(__file__).resolve().parent / "holdout_50_dataset.json"
    save_and_freeze_holdout_dataset(out_file)
