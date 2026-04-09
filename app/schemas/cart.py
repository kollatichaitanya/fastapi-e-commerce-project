from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class CartItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=100)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=100)


class CartItemRead(BaseModel):
    id: int
    product_id: int
    product_name: str
    sku: str
    quantity: int
    unit_price_snapshot: Decimal
    line_total: Decimal
    inventory_available: int


class CartRead(BaseModel):
    id: int
    user_id: int
    item_count: int
    subtotal: Decimal
    created_at: datetime
    updated_at: datetime
    items: list[CartItemRead] = Field(default_factory=list)

