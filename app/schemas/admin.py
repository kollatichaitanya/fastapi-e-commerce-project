from decimal import Decimal

from pydantic import BaseModel, Field


class TopProduct(BaseModel):
    product_id: int | None
    product_name: str
    quantity_sold: int
    revenue: Decimal


class DashboardMetrics(BaseModel):
    total_users: int
    total_products: int
    total_orders: int
    pending_orders: int
    paid_orders: int
    revenue_total: Decimal
    average_order_value: Decimal
    top_products: list[TopProduct] = Field(default_factory=list)
