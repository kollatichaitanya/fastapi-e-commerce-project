from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.enums import CouponType
from app.schemas.common import ORMModel


class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str | None = Field(default=None, max_length=140)
    description: str | None = None
    is_active: bool = True


class CategoryRead(ORMModel):
    id: int
    name: str
    slug: str
    description: str | None
    is_active: bool
    created_at: datetime


class ProductImageRead(ORMModel):
    id: int
    url: str
    alt_text: str | None
    position: int


class ProductCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    slug: str | None = Field(default=None, max_length=200)
    description: str | None = None
    sku: str = Field(min_length=2, max_length=80)
    price: Decimal = Field(gt=0)
    compare_at_price: Decimal | None = None
    currency: str = Field(default="USD", min_length=3, max_length=8)
    inventory: int = Field(default=0, ge=0)
    rating: Decimal = Field(default=Decimal("0.00"), ge=0, le=5)
    is_active: bool = True
    category_id: int
    image_urls: list[str] = Field(default_factory=list)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    slug: str | None = Field(default=None, max_length=200)
    description: str | None = None
    sku: str | None = Field(default=None, min_length=2, max_length=80)
    price: Decimal | None = Field(default=None, gt=0)
    compare_at_price: Decimal | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=8)
    inventory: int | None = Field(default=None, ge=0)
    rating: Decimal | None = Field(default=None, ge=0, le=5)
    is_active: bool | None = None
    category_id: int | None = None
    image_urls: list[str] | None = None


class ProductRead(ORMModel):
    id: int
    name: str
    slug: str
    description: str | None
    sku: str
    price: Decimal
    compare_at_price: Decimal | None
    currency: str
    inventory: int
    rating: Decimal
    is_active: bool
    created_at: datetime
    category: CategoryRead
    images: list[ProductImageRead] = Field(default_factory=list)


class CouponCreate(BaseModel):
    code: str = Field(min_length=3, max_length=64)
    description: str | None = None
    discount_type: CouponType
    discount_value: Decimal = Field(gt=0)
    minimum_order_amount: Decimal | None = Field(default=None, ge=0)
    usage_limit: int | None = Field(default=None, ge=1)
    expires_at: datetime | None = None
    is_active: bool = True


class CouponRead(ORMModel):
    id: int
    code: str
    description: str | None
    discount_type: CouponType
    discount_value: Decimal
    minimum_order_amount: Decimal | None
    usage_limit: int | None
    used_count: int
    expires_at: datetime | None
    is_active: bool

