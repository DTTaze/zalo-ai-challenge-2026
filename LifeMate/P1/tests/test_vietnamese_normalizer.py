import pytest
from P1.agent.vietnamese_normalizer import VietnameseArgumentNormalizer

def test_fan_speed_disambiguation():
    # Khi model nhầm lẫn truyền device_id='3'
    bad_args = {"device_id": "3", "power": "on"}
    query = "Bật quạt phòng làm việc số 3 đi"
    fixed = VietnameseArgumentNormalizer.normalize_tool_call("smart_home.fan_set", bad_args, query)
    # device_id='3' phải được bóc tách sang speed=3 và loại bỏ device_id giả mạo
    assert "device_id" not in fixed
    assert fixed["speed"] == 3
    assert fixed["power"] == "on"

def test_climate_temperature():
    args = {"device_id": "climate_living"}
    query = "Bật điều hòa phòng khách 26 độ C"
    fixed = VietnameseArgumentNormalizer.normalize_tool_call("smart_home.climate_set", args, query)
    assert fixed["temperature"] == 26.0
    assert fixed["power"] == "on"

def test_currency_normalization():
    assert VietnameseArgumentNormalizer.normalize_currency_amount("Chuyển 500 nghìn cho mẹ") == 500000
    assert VietnameseArgumentNormalizer.normalize_currency_amount("Bắn 1 triệu rưỡi tiền trọ") == 1500000
    assert VietnameseArgumentNormalizer.normalize_currency_amount("Chuyển 2.5 triệu") == 2500000
