"""
schemas.py
----------
Các Pydantic model dùng để validate dữ liệu vào/ra cho từng Endpoint.
"""

from pydantic import BaseModel, Field


class AssignOrderRequest(BaseModel):
    order_id: str = Field(..., examples=["ORD-1001"])
    driver_id: str = Field(..., examples=["DRV-007"])


class UpdateOrderStatusRequest(BaseModel):
    order_id: str = Field(..., examples=["ORD-1001"])
    new_status: str = Field(
        ..., examples=["PICKING_UP", "DELIVERING", "DELIVERED"]
    )


class GenericResponse(BaseModel):
    status: str
    reason: str | None = None
    data: dict | None = None
