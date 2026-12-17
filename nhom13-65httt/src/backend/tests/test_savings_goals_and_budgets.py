"""
Kiểm thử toàn diện Module Tiến độ Ngân sách Tháng & Mục tiêu Tiết kiệm:
1. Phân ngưỡng 3 màu ngân sách (`SAFE < 75%`, `WARNING 75-99.9%`, `OVER_BUDGET >= 100%`, `NO_BUDGET`).
2. Tính dự báo cán đích mục tiêu (`enrich_goal_projection`: progress_pct, remaining, required_monthly_saving, ETA, on_track).
3. Yêu cầu JWT cho toàn bộ endpoint `/api/v1/planning/*`.
4. Chặn rút vượt số dư hiện có trong mục tiêu (400) & tự chuyển trạng thái `COMPLETED` khi nạp đủ mục tiêu.
5. Kiểm tra Gemini Chat Agent có đủ 8 tools bao gồm `get_budget_progress_and_savings_goals`.
"""

from datetime import date
from fastapi.testclient import TestClient

from ai_service.chat_agent.gemini_agent import GeminiFinanceChatAgent
from ai_service.planning import classify_budget_status, enrich_goal_projection
from api.dependencies import get_db
from api.main import app
from api.security import get_current_user

client = TestClient(app)


def test_classify_budget_status_thresholds():
    assert classify_budget_status(1000000, 0) == "NO_BUDGET"
    assert classify_budget_status(2000000, 4000000) == "SAFE"       # 50%
    assert classify_budget_status(2999999, 4000000) == "SAFE"       # 74.99%
    assert classify_budget_status(3000000, 4000000) == "WARNING"    # 75%
    assert classify_budget_status(3999999, 4000000) == "WARNING"    # 99.99%
    assert classify_budget_status(4000000, 4000000) == "OVER_BUDGET"  # 100%
    assert classify_budget_status(4500000, 4000000) == "OVER_BUDGET"  # 112.5%


def test_enrich_goal_projection_on_track_and_behind():
    today = date(2026, 12, 17)

    # 1. Đúng tiến độ: còn thiếu 10 triệu, còn ~5 tháng (150 ngày) -> cần 2 triệu/tháng; tốc độ thật = 2.5 triệu/tháng
    g1 = enrich_goal_projection(
        {"goal_id": 1, "goal_name": "Quỹ dự phòng", "target_amount": 20000000, "current_amount": 10000000, "target_date": "2027-05-16"},
        avg_monthly_savings=2500000.0,
        today=today,
    )
    assert g1["progress_pct"] == 50.0
    assert g1["remaining_amount"] == 10000000.0
    assert g1["required_monthly_saving"] == 2000000.0
    assert g1["estimated_months_to_goal"] == 4
    assert g1["on_track"] is True

    # 2. Chậm tiến độ: tốc độ thật chỉ 1 triệu/tháng < 2 triệu/tháng
    g2 = enrich_goal_projection(
        {"goal_id": 2, "goal_name": "Mua laptop", "target_amount": 20000000, "current_amount": 10000000, "target_date": "2027-05-16"},
        avg_monthly_savings=1000000.0,
        today=today,
    )
    assert g2["estimated_months_to_goal"] == 10
    assert g2["on_track"] is False

    # 3. Đã hoàn thành 100%
    g3 = enrich_goal_projection(
        {"goal_id": 3, "goal_name": "Du lịch", "target_amount": 5000000, "current_amount": 5500000, "target_date": "2027-01-01"},
        avg_monthly_savings=0.0,
        today=today,
    )
    assert g3["progress_pct"] == 100.0
    assert g3["remaining_amount"] == 0.0
    assert g3["estimated_months_to_goal"] == 0
    assert g3["on_track"] is True


def test_planning_endpoints_require_jwt():
    assert client.get("/api/v1/planning/budget-progress").status_code == 401
    assert client.get("/api/v1/planning/goals").status_code == 401
    assert client.post("/api/v1/planning/goals", json={"goal_name": "Test", "target_amount": 1000000}).status_code == 401
    assert client.post("/api/v1/planning/goals/1/contribute", json={"amount": 500000}).status_code == 401
    assert client.delete("/api/v1/planning/goals/1").status_code == 401


def test_contribute_blocks_overdraw_and_marks_completed():
    class _FakeMappings:
        def __init__(self, row):
            self._row = row

        def first(self):
            return self._row

    class _FakeResult:
        def __init__(self, row=None):
            self._row = row

        def mappings(self):
            return _FakeMappings(self._row)

    class _GoalDB:
        def __init__(self, current_amount=1000000.0, target_amount=2000000.0):
            self.current_amount = current_amount
            self.target_amount = target_amount

        def execute(self, query, params=None):
            sql = str(query)
            if "FROM savings_goals" in sql:
                return _FakeResult({
                    "goal_id": 10,
                    "goal_name": "Quỹ Laptop",
                    "target_amount": self.target_amount,
                    "current_amount": self.current_amount,
                    "status": "ACTIVE",
                })
            return _FakeResult(None)

        def commit(self):
            return None

    app.dependency_overrides[get_current_user] = lambda: {"user_id": 1, "email": "demo@finance.local"}
    app.dependency_overrides[get_db] = lambda: _GoalDB(current_amount=1000000.0, target_amount=2000000.0)
    try:
        # 1. Rút 1.5 triệu khi chỉ có 1 triệu -> 400
        r_over = client.post("/api/v1/planning/goals/10/contribute", json={"amount": -1500000})
        assert r_over.status_code == 400

        # 2. Nạp 1 triệu -> chạm đúng 2 triệu -> COMPLETED
        r_done = client.post("/api/v1/planning/goals/10/contribute", json={"amount": 1000000, "note": "Hoàn tất quỹ"})
        assert r_done.status_code == 200
        body = r_done.json()
        assert body["current_amount"] == 2000000.0
        assert body["goal_status"] == "COMPLETED"
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)


def test_gemini_agent_exposes_budget_and_savings_goals_tool():
    agent = GeminiFinanceChatAgent(user_id=1)
    tool_names = [fn.__name__ for fn in agent._build_tools()]
    assert "get_budget_progress_and_savings_goals" in tool_names
    assert len(tool_names) == 8
