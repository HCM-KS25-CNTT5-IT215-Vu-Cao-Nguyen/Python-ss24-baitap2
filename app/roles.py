"""
roles.py
--------
Định nghĩa các vai trò (Roles) trong hệ thống FlashMove và bảng
ánh xạ quyền hạn (Permission Map) cho từng Endpoint + HTTP Method.

Đây là "nguồn sự thật duy nhất" (single source of truth) để Middleware
tra cứu khi kiểm tra quyền truy cập.
"""

from enum import Enum


class Role(str, Enum):
    """3 vai trò hợp lệ trong hệ thống FlashMove."""

    DISPATCHER = "DISPATCHER"                # Tổng đài viên / Điều phối
    DRIVER = "DRIVER"                         # Tài xế
    CUSTOMER_SUPPORT = "CUSTOMER_SUPPORT"     # Chăm sóc khách hàng


# Bảng phân quyền: key = (path, method) -> set các Role được phép gọi.
# Middleware sẽ dùng bảng này để so khớp mọi request đi vào.
ROUTE_PERMISSIONS: dict[tuple[str, str], set[Role]] = {
    ("/api/v1/orders/assign", "POST"): {Role.DISPATCHER},
    ("/api/v1/orders/status", "PATCH"): {Role.DISPATCHER, Role.DRIVER},
    ("/api/v1/orders/track", "GET"): {
        Role.DISPATCHER,
        Role.DRIVER,
        Role.CUSTOMER_SUPPORT,
    },
}

# Danh sách các domain (Origin) được phép gọi API - dùng cho CORS Whitelist.
ALLOWED_ORIGINS: list[str] = [
    "https://driver.flashmove.io",     # Driver App (mobile)
    "https://hub.flashmove.io",        # Coordinator Dashboard (web)
]

# Các HTTP Method được phép trong toàn hệ thống.
ALLOWED_METHODS: list[str] = ["GET", "POST", "PATCH"]

# Các Header được phép gửi kèm request.
ALLOWED_HEADERS: list[str] = ["Content-Type", "X-Role-Identity"]
