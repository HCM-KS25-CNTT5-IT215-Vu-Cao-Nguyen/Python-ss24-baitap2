"""
middleware.py
-------------
Custom Middleware chịu trách nhiệm chặn/duyệt MỌI request đi qua hệ thống
FlashMove dựa trên vai trò (Role) được gửi kèm trong Header
`X-Role-Identity`.

Luồng xử lý:
1. Xác định (path, method) của request hiện tại.
2. Nếu (path, method) không nằm trong bảng ROUTE_PERMISSIONS (ví dụ:
   /docs, /openapi.json, /health...) => cho qua, không kiểm tra RBAC.
3. Nếu có trong bảng:
   a. Thiếu Header X-Role-Identity  -> 401 Unauthorized.
   b. Header chứa giá trị không phải Role hợp lệ -> 403 Forbidden.
   c. Role hợp lệ nhưng KHÔNG nằm trong danh sách được phép của
      (path, method) -> 403 Forbidden, đúng theo định dạng JSON yêu cầu:
      {"status": "Rejected", "reason": "Unauthorized action for this role"}
   d. Role nằm trong danh sách được phép -> cho request đi tiếp
      xuống Endpoint xử lý nghiệp vụ.
"""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.roles import ROUTE_PERMISSIONS, Role

ROLE_HEADER_NAME = "X-Role-Identity"


class RoleAuthorizationMiddleware(BaseHTTPMiddleware):
    """Middleware phân quyền tập trung (RBAC) cho toàn bộ ứng dụng."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        path = request.url.path
        method = request.method.upper()

        # Endpoint không nằm trong bảng phân quyền (vd: /docs, /openapi.json)
        # thì không thuộc phạm vi kiểm soát RBAC -> cho qua bình thường.
        required_roles = ROUTE_PERMISSIONS.get((path, method))
        if required_roles is None:
            return await call_next(request)

        # Bóc tách vai trò từ Header của Request.
        raw_role = request.headers.get(ROLE_HEADER_NAME)

        if not raw_role:
            return JSONResponse(
                status_code=401,
                content={
                    "status": "Rejected",
                    "reason": f"Missing required header: {ROLE_HEADER_NAME}",
                },
            )

        # Chuẩn hoá và kiểm tra Role có hợp lệ (nằm trong Enum) hay không.
        try:
            role = Role(raw_role.strip().upper())
        except ValueError:
            return JSONResponse(
                status_code=403,
                content={
                    "status": "Rejected",
                    "reason": "Unauthorized action for this role",
                },
            )

        # So sánh vai trò với danh sách quyền hạn yêu cầu của API.
        if role not in required_roles:
            return JSONResponse(
                status_code=403,
                content={
                    "status": "Rejected",
                    "reason": "Unauthorized action for this role",
                },
            )

        # Vai trò hợp lệ => cho phép xử lý tiếp, gắn role vào request.state
        # để Endpoint có thể sử dụng lại nếu cần (ví dụ ghi log).
        request.state.role = role
        return await call_next(request)
