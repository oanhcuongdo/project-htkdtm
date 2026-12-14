from src.backend.etl.cleaner import (
    calculate_completeness_score,
    calculate_risk_score,
    estimate_monthly_total_cost,
    extract_area_from_text,
    normalize_district_name,
)
from src.backend.etl.gemini_extractor import extract_fees_regex


def test_normalize_district_name_handles_corrupted_and_address_fallback():
    assert normalize_district_name("Quận tháng 24 m 2 Long Biên") == "Quận Long Biên"
    assert normalize_district_name("Huyện tháng 20 m 2 Thanh Trì") == "Huyện Thanh Trì"
    assert normalize_district_name("Quận Hà Nội", street="57 Tô Hiến Thành, Phường Hà Đông, Hà Nội") == "Quận Hà Đông"
    assert normalize_district_name("Sóc Sơn") == "Huyện Sóc Sơn"


def test_extract_area_from_text_parses_valid_square_meters():
    assert extract_area_from_text("Phòng trọ 25m2 khép kín", "") == 25.0
    assert extract_area_from_text("CCMN mới", "Diện tích: 32,5 m 2 full đồ") == 32.5
    assert extract_area_from_text("Ngõ rộng 3m cách mặt phố 20m", "") is None


def test_extract_fees_regex_and_total_cost_calculation():
    fees = extract_fees_regex(
        "Phòng trọ sinh viên",
        "Điện 3.8k/số, nước 100k/người, dịch vụ 150k, cọc 1 tháng",
        listed_price=3_500_000,
    )
    assert fees["electricity_cost"] == 3800.0
    assert fees["water_cost"] == 100000.0
    assert fees["service_cost"] == 150000.0
    assert fees["deposit_amount"] == 3_500_000.0

    total = estimate_monthly_total_cost(3_500_000, 3800.0, 100000.0, 150000.0)
    assert total == 3_500_000 + 3800.0 * 70 + 100000.0 + 150000.0


def test_risk_and_completeness_scores_bounds():
    low_risk = calculate_risk_score(3_800_000, 25.0, "Phòng chính chủ Đống Đa", "Đầy đủ đồ", -5.0, False)
    high_risk = calculate_risk_score(900_000, 0, "Chung cư giá sốc cắt lỗ ib ngay", "Full đồ", -45.0, True)
    assert low_risk < high_risk
    assert 0 <= high_risk <= 100

    comp = calculate_completeness_score({
        "title": "Phòng trọ đẹp ngõ 175 Tây Sơn",
        "price": 3_500_000,
        "area": 24.0,
        "district": "Quận Đống Đa",
        "description": "Phòng có điều hòa, nóng lạnh, giờ giấc tự do, không chung chủ.",
        "images": ["https://example.com/1.jpg"],
        "electricity_cost": 3500,
        "deposit_amount": 3_500_000,
    })
    assert comp == 100.0
