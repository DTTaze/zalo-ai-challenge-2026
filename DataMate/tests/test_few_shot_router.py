import pytest
from src.domain.few_shot_router import FewShotRouter, _EXEMPLAR_BANK


def test_few_shot_router_retrieval():
    router = FewShotRouter()

    # Test 1: Best seller query retrieves best_seller_qty
    matches = router.retrieve("món nào bán chạy nhất tháng 6/2026", top_k=1)
    assert len(matches) == 1
    assert matches[0]["id"] == "best_seller_qty"
    assert matches[0]["exemplar"]["tool"] == "revenue_clean"
    assert matches[0]["exemplar"]["args"]["mode"] == "rank"

    # Test 2: Debt query retrieves debt_top_k
    matches_debt = router.retrieve("3 khách nào đang nợ nhiều nhất", top_k=1)
    assert len(matches_debt) == 1
    assert matches_debt[0]["id"] == "debt_top_k"
    assert matches_debt[0]["exemplar"]["tool"] == "debt_flow"

    # Test 3: Cancel rate query retrieves cancel_rate
    matches_cancel = router.retrieve("tỉ lệ đơn huỷ trong tháng 4 là bao nhiêu", top_k=1)
    assert len(matches_cancel) == 1
    assert matches_cancel[0]["id"] == "cancel_rate"
    assert matches_cancel[0]["exemplar"]["args"]["mode"] == "cancel_rate"

    matches_installment = router.retrieve("hợp đồng trả góp còn nợ và kỳ góp quá hạn", top_k=1)
    assert matches_installment[0]["id"] == "installment_debt_snapshot"

    # Test 4: Prompt rendering
    prompt = router.render_prompt_section("hôm nay có mấy đơn", top_k=1)
    assert "## VÍ DỤ THAM KHẢO TƯƠNG TỰ" in prompt
    assert "revenue_clean" in prompt or "order_count" in prompt

