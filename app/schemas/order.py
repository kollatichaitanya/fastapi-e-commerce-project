from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, EmailStr, Field

from app.models.enums import OrderStatus, PaymentStatus
from app.schemas.common import ORMModel


class CheckoutAddress(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=32)
    line1: str = Field(min_length=3, max_length=255)
    line2: str | None = Field(default=None, max_length=255)
    city: str = Field(min_length=2, max_length=120)
    state: str = Field(min_length=2, max_length=120)
    postal_code: str = Field(min_length=2, max_length=32)
    country: str = Field(min_length=2, max_length=120)


class CheckoutRequest(BaseModel):
    shipping_address: CheckoutAddress
    coupon_code: str | None = Field(default=None, max_length=64)
    notes: str | None = None
    payment_provider: str = Field(default="manual", max_length=120)


class OrderItemRead(ORMModel):
    id: int
    product_id: int | None
    product_name: str
    sku: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal


class PaymentRead(ORMModel):
    id: int
    provider: str
    transaction_id: str | None
    amount: Decimal
    status: PaymentStatus
    paid_at: datetime | None
    created_at: datetime


class OrderRead(ORMModel):
    id: int
    order_number: str
    status: OrderStatus
    payment_status: PaymentStatus
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    shipping_total: Decimal
    grand_total: Decimal
    coupon_code: str | None
    shipping_name: str
    shipping_email: EmailStr
    shipping_phone: str | None
    shipping_line1: str
    shipping_line2: str | None
    shipping_city: str
    shipping_state: str
    shipping_postal_code: str
    shipping_country: str
    notes: str | None
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemRead] = Field(default_factory=list)
    payments: list[PaymentRead] = Field(default_factory=list)


class OrderStatusUpdate(BaseModel):
    status: OrderStatus | None = None
    payment_status: PaymentStatus | None = None
    transaction_id: str | None = Field(default=None, max_length=255)

