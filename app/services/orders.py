from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.cart import Cart, CartItem
from app.models.catalog import Coupon
from app.models.enums import PaymentStatus
from app.models.order import Order, OrderItem, Payment
from app.models.user import User
from app.schemas.order import CheckoutRequest
from app.services.catalog import calculate_discount, get_coupon_by_code, validate_coupon
from app.utils.money import money


def _generate_order_number() -> str:
    return f"ORD-{datetime.now(UTC):%Y%m%d}-{uuid4().hex[:8].upper()}"


async def _load_checkout_cart(session: AsyncSession, user_id: int) -> Cart:
    cart = await session.scalar(
        select(Cart)
        .options(selectinload(Cart.items).selectinload(CartItem.product))
        .where(Cart.user_id == user_id)
    )
    if not cart or not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty.")
    return cart


async def _load_order(session: AsyncSession, order_id: int) -> Order:
    order = await session.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return order


async def create_order_from_cart(session: AsyncSession, user: User, payload: CheckoutRequest) -> Order:
    settings = get_settings()
    cart = await _load_checkout_cart(session, user.id)

    subtotal = money(0)
    prepared_items: list[dict] = []

    for item in cart.items:
        product = item.product
        if not product or not product.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart contains an unavailable product.")
        if item.quantity > product.inventory:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient inventory for {product.name}.",
            )

        unit_price = money(product.price)
        line_total = money(unit_price * item.quantity)
        subtotal += line_total
        prepared_items.append(
            {
                "product": product,
                "product_id": product.id,
                "product_name": product.name,
                "sku": product.sku,
                "quantity": item.quantity,
                "unit_price": unit_price,
                "line_total": line_total,
            }
        )

    coupon: Coupon | None = None
    discount_total = money(0)
    if payload.coupon_code:
        coupon = await get_coupon_by_code(session, payload.coupon_code)
        if not coupon:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Coupon not found.")
        validate_coupon(coupon, subtotal)
        discount_total = calculate_discount(coupon, subtotal)

    taxable_total = money(max(subtotal - discount_total, Decimal("0.00")))
    shipping_total = money(0 if subtotal >= settings.free_shipping_threshold else settings.shipping_flat_rate)
    tax_total = money(taxable_total * settings.tax_rate)
    grand_total = money(taxable_total + shipping_total + tax_total)

    address = payload.shipping_address
    order = Order(
        order_number=_generate_order_number(),
        user_id=user.id,
        subtotal=money(subtotal),
        discount_total=discount_total,
        tax_total=tax_total,
        shipping_total=shipping_total,
        grand_total=grand_total,
        coupon_code=coupon.code if coupon else None,
        shipping_name=address.full_name,
        shipping_email=address.email,
        shipping_phone=address.phone,
        shipping_line1=address.line1,
        shipping_line2=address.line2,
        shipping_city=address.city,
        shipping_state=address.state,
        shipping_postal_code=address.postal_code,
        shipping_country=address.country,
        notes=payload.notes,
    )
    session.add(order)
    await session.flush()

    for prepared in prepared_items:
        session.add(
            OrderItem(
                order_id=order.id,
                product_id=prepared["product_id"],
                product_name=prepared["product_name"],
                sku=prepared["sku"],
                quantity=prepared["quantity"],
                unit_price=prepared["unit_price"],
                line_total=prepared["line_total"],
            )
        )
        prepared["product"].inventory -= prepared["quantity"]

    session.add(
        Payment(
            order_id=order.id,
            provider=payload.payment_provider,
            amount=grand_total,
            status=PaymentStatus.PENDING,
        )
    )

    if coupon:
        coupon.used_count += 1

    for item in list(cart.items):
        await session.delete(item)

    await session.commit()
    return await _load_order(session, order.id)


async def list_orders_for_user(session: AsyncSession, user_id: int) -> list[Order]:
    result = await session.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.user_id == user_id)
        .order_by(Order.created_at.desc())
    )
    return list(result.all())


async def get_order_for_user(session: AsyncSession, user_id: int, order_id: int) -> Order:
    order = await _load_order(session, order_id)
    if order.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return order
