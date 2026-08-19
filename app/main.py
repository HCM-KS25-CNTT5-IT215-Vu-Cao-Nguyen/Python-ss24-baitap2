"""
main.py
-------
Entry point của Backend API FlashMove - hệ thống quản lý giao hàng nội bộ.

Bao gồm:
- Cấu hình CORS Whitelist đa domain (chỉ driver.flashmove.io & hub.flashmove.io).
- Gắn Custom Middleware phân quyền RBAC (RoleAuthorizationMiddleware).
- 3 Endpoint nghiệp vụ: assign / status / track theo đúng yêu cầu đề bài.

Chạy thử:
    uvicorn app.main:app --reload
"""

from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.middleware import RoleAuthorizationMiddleware
from app.roles import ALLOWED_HEADERS, ALLOWED_METHODS, ALLOWED_ORIGINS
from app.schemas import AssignOrderRequest, GenericResponse, UpdateOrderStatusRequest

app = FastAPI(
    title="FlashMove Delivery Management API",
    description=(
        "Backend nội bộ cho FlashMove - phân quyền RBAC theo vai trò "
        "(DISPATCHER / DRIVER / CUSTOMER_SUPPORT) và CORS Whitelist đa domain."
    ),
    version="1.0.0",
)

# ----------------------------------------------------------------------
# PHẦN 4: Cấu hình CORS Whitelist Đa Domain
# ----------------------------------------------------------------------
# Chỉ chấp nhận 2 domain hợp lệ: driver.flashmove.io và hub.flashmove.io.
# Mọi domain khác (kể cả localhost không khai báo hay domain lạ) đều bị
# CORSMiddleware của Starlette tự động từ chối (không gắn header
# Access-Control-Allow-Origin vào response).
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=ALLOWED_METHODS,          # GET, POST, PATCH
    allow_headers=ALLOWED_HEADERS,          # Content-Type, X-Role-Identity
)

# ----------------------------------------------------------------------
# PHẦN 2: Custom Middleware xác thực quyền hạn (RBAC)
# ----------------------------------------------------------------------
# Lưu ý về thứ tự: Starlette thực thi middleware theo kiểu LIFO (middleware
# được add SAU sẽ chạy TRƯỚC). Ta add RoleAuthorizationMiddleware SAU
# CORSMiddleware để đảm bảo: dù request bị chặn 403 bởi RBAC, response
# vẫn được CORSMiddleware bọc lại và gắn đúng header CORS tương ứng.
app.add_middleware(RoleAuthorizationMiddleware)


# ----------------------------------------------------------------------
# PHẦN 3: Các API Endpoints thực nghiệm
# ----------------------------------------------------------------------

# Dữ liệu giả lập (in-memory) để minh hoạ logic nghiệp vụ, không dùng DB thật.
_FAKE_ORDERS_DB = {
    "ORD-1001": {"status": "PENDING", "driver_id": None},
    "ORD-1002": {"status": "DELIVERING", "driver_id": "DRV-007"},
}


@app.post("/api/v1/orders/assign", response_model=GenericResponse, tags=["Orders"])
async def assign_order(payload: AssignOrderRequest, request: Request):
    """
    Gán đơn hàng cho tài xế.
    Chỉ vai trò DISPATCHER được phép gọi (được Middleware kiểm soát).
    """
    _FAKE_ORDERS_DB[payload.order_id] = {
        "status": "ASSIGNED",
        "driver_id": payload.driver_id,
    }
    return GenericResponse(
        status="OK",
        reason=None,
        data={
            "order_id": payload.order_id,
            "driver_id": payload.driver_id,
            "assigned_by_role": request.state.role.value,
            "assigned_at": datetime.now(timezone.utc).isoformat(),
        },
    )


@app.patch("/api/v1/orders/status", response_model=GenericResponse, tags=["Orders"])
async def update_order_status(payload: UpdateOrderStatusRequest, request: Request):
    """
    Cập nhật trạng thái đơn hàng.
    Chỉ DISPATCHER và DRIVER được phép gọi (được Middleware kiểm soát).
    """
    order = _FAKE_ORDERS_DB.setdefault(
        payload.order_id, {"status": "PENDING", "driver_id": None}
    )
    order["status"] = payload.new_status

    return GenericResponse(
        status="OK",
        reason=None,
        data={
            "order_id": payload.order_id,
            "new_status": payload.new_status,
            "updated_by_role": request.state.role.value,
        },
    )


@app.get("/api/v1/orders/track", response_model=GenericResponse, tags=["Orders"])
async def track_order(order_id: str, request: Request):
    """
    Xem tiến trình đơn hàng.
    Cả 3 vai trò (DISPATCHER, DRIVER, CUSTOMER_SUPPORT) đều có quyền truy cập.
    """
    order = _FAKE_ORDERS_DB.get(order_id)
    if order is None:
        return GenericResponse(status="NOT_FOUND", reason="Order does not exist")

    return GenericResponse(
        status="OK",
        reason=None,
        data={
            "order_id": order_id,
            "current_status": order["status"],
            "driver_id": order["driver_id"],
            "viewed_by_role": request.state.role.value,
        },
    )


@app.get("/health", tags=["System"])
async def health_check():
    """Endpoint kiểm tra hệ thống còn sống hay không (không nằm trong RBAC)."""
    return {"status": "UP"}
