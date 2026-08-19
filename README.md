# FlashMove — RBAC Middleware & CORS Whitelist (FastAPI)

Bài tập thực hành: xây dựng cơ chế **Middleware phân quyền theo vai trò
(RBAC)** và cấu hình **CORS Whitelist đa domain** để bảo vệ hệ thống quản
lý giao hàng nội bộ FlashMove.

## 1. Cấu trúc dự án

```
flashmove-rbac/
├── app/
│   ├── __init__.py
│   ├── main.py         # Khởi tạo FastAPI, cấu hình CORS, 3 endpoints
│   ├── middleware.py    # Custom Middleware kiểm tra RBAC (Phần 2)
│   ├── roles.py         # Enum Role + bảng phân quyền + whitelist CORS
│   └── schemas.py       # Pydantic models cho request/response
├── tests/
│   └── test_rbac.py     # 3 kịch bản bắt buộc + các case mở rộng
├── requirements.txt
└── README.md
```

## 2. Cài đặt & chạy

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

uvicorn app.main:app --reload
# Server chạy tại http://127.0.0.1:8000
# Swagger UI: http://127.0.0.1:8000/docs
```

## 3. Đối chiếu với yêu cầu đề bài

### Phần 1 — Phân tầng vai trò (`app/roles.py`)
- `DISPATCHER`: phân bổ đơn, hủy đơn, phạt tài xế.
- `DRIVER`: cập nhật trạng thái đơn đang giao.
- `CUSTOMER_SUPPORT`: chỉ xem, không sửa.

### Phần 2 — Middleware xác thực quyền hạn (`app/middleware.py`)
- `RoleAuthorizationMiddleware` kế thừa `BaseHTTPMiddleware`, chặn **mọi**
  request đi qua ứng dụng.
- Bóc tách vai trò từ header `X-Role-Identity`.
- So khớp với bảng `ROUTE_PERMISSIONS` (path + method → set các Role).
- Vai trò không hợp lệ / không đủ quyền → trả về đúng định dạng:
  ```json
  {"status": "Rejected", "reason": "Unauthorized action for this role"}
  ```
  với mã lỗi `403 Forbidden`.
- Thiếu hẳn header → `401 Unauthorized` (mở rộng thêm để hệ thống rõ ràng
  hơn, không ảnh hưởng tới 3 kịch bản bắt buộc).

### Phần 3 — API Endpoints (`app/main.py`)
| Endpoint | Method | Vai trò được phép |
|---|---|---|
| `/api/v1/orders/assign` | POST | `DISPATCHER` |
| `/api/v1/orders/status` | PATCH | `DISPATCHER`, `DRIVER` |
| `/api/v1/orders/track` | GET | `DISPATCHER`, `DRIVER`, `CUSTOMER_SUPPORT` |

### Phần 4 — CORS Whitelist đa domain (`app/main.py`)
- Chỉ 2 domain được whitelist: `https://driver.flashmove.io` và
  `https://hub.flashmove.io`. Mọi domain khác (kể cả localhost không khai
  báo) đều bị `CORSMiddleware` từ chối — không gắn header
  `Access-Control-Allow-Origin`.
- Chỉ cho phép method: `GET`, `POST`, `PATCH`.
- Chỉ cho phép header: `Content-Type`, `X-Role-Identity`.
- **Thứ tự middleware quan trọng**: `CORSMiddleware` được `add_middleware`
  **trước** `RoleAuthorizationMiddleware`. Vì Starlette thực thi middleware
  theo thứ tự LIFO (thêm sau chạy trước), nên `RoleAuthorizationMiddleware`
  sẽ chạy trước để kiểm tra quyền, nhưng response (kể cả response lỗi 403)
  vẫn được `CORSMiddleware` bọc lại ở lớp ngoài cùng để gắn đúng header CORS.

## 4. Kịch bản kiểm thử (Test Cases)

Chạy toàn bộ test:

```bash
pytest -v
```

File `tests/test_rbac.py` bao gồm:

1. **Kịch bản 1 (Chặn quyền)** — `X-Role-Identity: DRIVER` gọi
   `POST /api/v1/orders/assign` → **403 Forbidden**.
2. **Kịch bản 2 (Duyệt quyền)** — `X-Role-Identity: DISPATCHER` gọi
   `POST /api/v1/orders/assign` → **200 OK**.
3. **Kịch bản 3 (CORS)** — Request kèm `Origin: https://evil-competitor.com`
   → response **không** chứa header `Access-Control-Allow-Origin` (test cả
   request thường lẫn preflight `OPTIONS`), đồng thời domain hợp lệ
   (`hub.flashmove.io`) vẫn được cấp header CORS bình thường.

Ngoài ra còn có các test mở rộng: thiếu header (401), role không tồn tại
trong hệ thống (403), cả 3 vai trò đều xem được `/track` (200),
`CUSTOMER_SUPPORT` không được cập nhật trạng thái (403), `DRIVER` cập nhật
trạng thái thành công (200).

## 5. Test thủ công bằng `curl`

```bash
# Kịch bản 1: DRIVER gọi assign -> 403
curl -i -X POST http://127.0.0.1:8000/api/v1/orders/assign \
  -H "X-Role-Identity: DRIVER" \
  -H "Content-Type: application/json" \
  -d '{"order_id":"ORD-1001","driver_id":"DRV-007"}'

# Kịch bản 2: DISPATCHER gọi assign -> 200
curl -i -X POST http://127.0.0.1:8000/api/v1/orders/assign \
  -H "X-Role-Identity: DISPATCHER" \
  -H "Content-Type: application/json" \
  -d '{"order_id":"ORD-1001","driver_id":"DRV-007"}'

# Kịch bản 3: Origin lạ -> không có header Access-Control-Allow-Origin
curl -i -X GET "http://127.0.0.1:8000/api/v1/orders/track?order_id=ORD-1002" \
  -H "X-Role-Identity: DISPATCHER" \
  -H "Origin: https://evil-competitor.com"
```
