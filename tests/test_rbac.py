"""
test_rbac.py
------------
Bộ kịch bản kiểm thử (Test Cases) cho hệ thống phân quyền FlashMove.

Bao gồm chính xác 3 kịch bản theo yêu cầu đề bài, cộng thêm một vài
kịch bản mở rộng để đảm bảo Middleware hoạt động đúng ở mọi trường hợp
biên (thiếu header, role không hợp lệ, GET /track cho cả 3 vai trò...).

Chạy:
    pytest -v
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

ASSIGN_URL = "/api/v1/orders/assign"
STATUS_URL = "/api/v1/orders/status"
TRACK_URL = "/api/v1/orders/track"


# ---------------------------------------------------------------------
# Kịch bản 1 (Chặn quyền)
# Header X-Role-Identity: DRIVER gọi vào /orders/assign => mong đợi 403
# ---------------------------------------------------------------------
def test_scenario_1_driver_bi_chan_khi_goi_assign():
    response = client.post(
        ASSIGN_URL,
        headers={"X-Role-Identity": "DRIVER"},
        json={"order_id": "ORD-1001", "driver_id": "DRV-007"},
    )
    assert response.status_code == 403
    body = response.json()
    assert body["status"] == "Rejected"
    assert body["reason"] == "Unauthorized action for this role"


# ---------------------------------------------------------------------
# Kịch bản 2 (Duyệt quyền)
# Header X-Role-Identity: DISPATCHER gọi vào /orders/assign => mong đợi 200
# ---------------------------------------------------------------------
def test_scenario_2_dispatcher_duoc_phep_goi_assign():
    response = client.post(
        ASSIGN_URL,
        headers={"X-Role-Identity": "DISPATCHER"},
        json={"order_id": "ORD-1001", "driver_id": "DRV-007"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "OK"
    assert body["data"]["driver_id"] == "DRV-007"


# ---------------------------------------------------------------------
# Kịch bản 3 (CORS)
# Request có Origin: https://evil-competitor.com
# => Hệ thống KHÔNG trả header Access-Control-Allow-Origin cho domain này.
# ---------------------------------------------------------------------
def test_scenario_3_cors_tu_choi_domain_la():
    response = client.get(
        TRACK_URL,
        params={"order_id": "ORD-1002"},
        headers={
            "X-Role-Identity": "DISPATCHER",
            "Origin": "https://evil-competitor.com",
        },
    )
    # Request nghiệp vụ vẫn có thể xử lý (vì đây không phải preflight),
    # nhưng điểm mấu chốt là KHÔNG có header CORS cho domain lạ.
    assert "access-control-allow-origin" not in response.headers


def test_scenario_3b_cors_preflight_domain_la_bi_tu_choi():
    """Giả lập preflight request (OPTIONS) từ domain lạ."""
    response = client.options(
        TRACK_URL,
        headers={
            "Origin": "https://evil-competitor.com",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-Role-Identity",
        },
    )
    assert "access-control-allow-origin" not in response.headers


def test_scenario_3c_cors_chap_nhan_domain_hop_le():
    """Domain hợp lệ (hub.flashmove.io) phải được cấp header CORS."""
    response = client.options(
        TRACK_URL,
        headers={
            "Origin": "https://hub.flashmove.io",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-Role-Identity",
        },
    )
    assert response.headers.get("access-control-allow-origin") == "https://hub.flashmove.io"


# ---------------------------------------------------------------------
# Các kịch bản bổ sung để phủ đầy đủ chức năng của Middleware & Endpoint
# ---------------------------------------------------------------------
def test_thieu_header_role_tra_ve_401():
    response = client.get(TRACK_URL, params={"order_id": "ORD-1002"})
    assert response.status_code == 401


def test_role_khong_hop_le_tra_ve_403():
    response = client.get(
        TRACK_URL,
        params={"order_id": "ORD-1002"},
        headers={"X-Role-Identity": "ADMIN_HACKER"},
    )
    assert response.status_code == 403


def test_ca_3_vai_tro_deu_xem_duoc_track():
    for role in ("DISPATCHER", "DRIVER", "CUSTOMER_SUPPORT"):
        response = client.get(
            TRACK_URL,
            params={"order_id": "ORD-1002"},
            headers={"X-Role-Identity": role},
        )
        assert response.status_code == 200, f"Role {role} phải xem được /track"


def test_customer_support_khong_duoc_cap_nhat_status():
    response = client.patch(
        STATUS_URL,
        headers={"X-Role-Identity": "CUSTOMER_SUPPORT"},
        json={"order_id": "ORD-1002", "new_status": "DELIVERED"},
    )
    assert response.status_code == 403


def test_driver_duoc_cap_nhat_status():
    response = client.patch(
        STATUS_URL,
        headers={"X-Role-Identity": "DRIVER"},
        json={"order_id": "ORD-1002", "new_status": "DELIVERED"},
    )
    assert response.status_code == 200
