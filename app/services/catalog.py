from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.catalog import Category, Coupon, Product, ProductImage
from app.models.enums import CouponType
from app.schemas.catalog import CategoryCreate, CouponCreate, ProductCreate, ProductUpdate
from app.utils.money import money
from app.utils.text import slugify


async def _unique_slug(
    session: AsyncSession,
    model: type[Category] | type[Product],
    raw_value: str,
    current_id: int | None = None,
) -> str:
    base_slug = slugify(raw_value)
    candidate = base_slug
    suffix = 1

    while True:
        existing = await session.scalar(select(model).where(model.slug == candidate))
        if not existing or (current_id is not None and existing.id == current_id):
            return candidate
        suffix += 1
        candidate = f"{base_slug}-{suffix}"


async def get_category_or_404(session: AsyncSession, category_id: int) -> Category:
    category = await session.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    return category


async def get_product_or_404(session: AsyncSession, product_id: int) -> Product:
    product = await session.scalar(
        select(Product)
        .options(selectinload(Product.category), selectinload(Product.images))
        .where(Product.id == product_id)
    )
    if not product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    return product


async def create_category(session: AsyncSession, payload: CategoryCreate) -> Category:
    existing = await session.scalar(select(Category).where(Category.name == payload.name))
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category name already exists.")

    category = Category(
        name=payload.name,
        slug=await _unique_slug(session, Category, payload.slug or payload.name),
        description=payload.description,
        is_active=payload.is_active,
    )
    session.add(category)
    await session.commit()
    await session.refresh(category)
    return category


async def create_product(session: AsyncSession, payload: ProductCreate) -> Product:
    await get_category_or_404(session, payload.category_id)

    existing_sku = await session.scalar(select(Product).where(Product.sku == payload.sku.upper()))
    if existing_sku:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="SKU already exists.")

    product = Product(
        name=payload.name,
        slug=await _unique_slug(session, Product, payload.slug or payload.name),
        description=payload.description,
        sku=payload.sku.upper(),
        price=money(payload.price),
        compare_at_price=money(payload.compare_at_price) if payload.compare_at_price is not None else None,
        currency=payload.currency.upper(),
        inventory=payload.inventory,
        rating=money(payload.rating),
        is_active=payload.is_active,
        category_id=payload.category_id,
        images=[ProductImage(url=url, position=index) for index, url in enumerate(payload.image_urls)],
    )
    session.add(product)
    await session.commit()
    return await get_product_or_404(session, product.id)


async def update_product(session: AsyncSession, product: Product, payload: ProductUpdate) -> Product:
    data = payload.model_dump(exclude_unset=True)

    if "category_id" in data and data["category_id"] is not None:
        await get_category_or_404(session, data["category_id"])

    if "sku" in data and data["sku"]:
        existing = await session.scalar(
            select(Product).where(Product.sku == data["sku"].upper(), Product.id != product.id)
        )
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="SKU already exists.")
        product.sku = data["sku"].upper()

    if "name" in data and data["name"]:
        product.name = data["name"]

    if "slug" in data or "name" in data:
        slug_source = data.get("slug") or product.name
        product.slug = await _unique_slug(session, Product, slug_source, current_id=product.id)

    if "description" in data:
        product.description = data["description"]
    if "price" in data and data["price"] is not None:
        product.price = money(data["price"])
    if "compare_at_price" in data:
        product.compare_at_price = money(data["compare_at_price"]) if data["compare_at_price"] is not None else None
    if "currency" in data and data["currency"]:
        product.currency = data["currency"].upper()
    if "inventory" in data and data["inventory"] is not None:
        product.inventory = data["inventory"]
    if "rating" in data and data["rating"] is not None:
        product.rating = money(data["rating"])
    if "is_active" in data and data["is_active"] is not None:
        product.is_active = data["is_active"]
    if "category_id" in data and data["category_id"] is not None:
        product.category_id = data["category_id"]
    if "image_urls" in data and data["image_urls"] is not None:
        product.images = [ProductImage(url=url, position=index) for index, url in enumerate(data["image_urls"])]

    await session.commit()
    return await get_product_or_404(session, product.id)


async def create_coupon(session: AsyncSession, payload: CouponCreate) -> Coupon:
    normalized_code = payload.code.strip().upper()
    existing = await session.scalar(select(Coupon).where(Coupon.code == normalized_code))
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Coupon code already exists.")

    coupon = Coupon(
        code=normalized_code,
        description=payload.description,
        discount_type=payload.discount_type,
        discount_value=money(payload.discount_value),
        minimum_order_amount=money(payload.minimum_order_amount) if payload.minimum_order_amount is not None else None,
        usage_limit=payload.usage_limit,
        expires_at=payload.expires_at,
        is_active=payload.is_active,
    )
    session.add(coupon)
    await session.commit()
    await session.refresh(coupon)
    return coupon


async def get_coupon_by_code(session: AsyncSession, code: str) -> Coupon | None:
    return await session.scalar(select(Coupon).where(Coupon.code == code.strip().upper()))


def calculate_discount(coupon: Coupon, subtotal: Decimal) -> Decimal:
    if coupon.discount_type == CouponType.PERCENT:
        return money(subtotal * (coupon.discount_value / Decimal("100")))
    return money(min(subtotal, coupon.discount_value))


def validate_coupon(coupon: Coupon, subtotal: Decimal) -> None:
    now = datetime.now(UTC)
    if not coupon.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Coupon is inactive.")
    expires_at = coupon.expires_at
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at and expires_at < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Coupon has expired.")
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Coupon usage limit reached.")
    if coupon.minimum_order_amount is not None and subtotal < coupon.minimum_order_amount:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order does not meet coupon minimum.")
