from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cart import Cart, CartItem
from app.models.catalog import Product
from app.schemas.cart import CartItemCreate, CartItemRead, CartItemUpdate, CartRead
from app.utils.money import money


async def _load_cart(session: AsyncSession, user_id: int) -> Cart:
    cart = await session.scalar(
        select(Cart)
        .execution_options(populate_existing=True)
        .options(selectinload(Cart.items).selectinload(CartItem.product))
        .where(Cart.user_id == user_id)
    )

    if cart:
        return cart

    cart = Cart(user_id=user_id)
    session.add(cart)
    await session.commit()
    await session.refresh(cart)
    return await _load_cart(session, user_id)


async def _get_product(session: AsyncSession, product_id: int) -> Product:
    product = await session.get(Product, product_id)
    if not product or not product.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found or inactive.")
    return product


def _to_cart_response(cart: Cart) -> CartRead:
    items: list[CartItemRead] = []
    subtotal = money(0)
    item_count = 0

    for item in cart.items:
        product = item.product
        line_total = money(item.unit_price_snapshot * item.quantity)
        subtotal += line_total
        item_count += item.quantity
        items.append(
            CartItemRead(
                id=item.id,
                product_id=item.product_id,
                product_name=product.name if product else "Unavailable product",
                sku=product.sku if product else "N/A",
                quantity=item.quantity,
                unit_price_snapshot=money(item.unit_price_snapshot),
                line_total=line_total,
                inventory_available=product.inventory if product else 0,
            )
        )

    return CartRead(
        id=cart.id,
        user_id=cart.user_id,
        item_count=item_count,
        subtotal=money(subtotal),
        created_at=cart.created_at,
        updated_at=cart.updated_at,
        items=items,
    )


async def get_cart(session: AsyncSession, user_id: int) -> CartRead:
    cart = await _load_cart(session, user_id)
    return _to_cart_response(cart)


async def add_item_to_cart(session: AsyncSession, user_id: int, payload: CartItemCreate) -> CartRead:
    cart = await _load_cart(session, user_id)
    product = await _get_product(session, payload.product_id)

    existing_item = next((item for item in cart.items if item.product_id == payload.product_id), None)
    new_quantity = payload.quantity + (existing_item.quantity if existing_item else 0)
    if new_quantity > product.inventory:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Requested quantity exceeds inventory.")

    if existing_item:
        existing_item.quantity = new_quantity
        existing_item.unit_price_snapshot = money(product.price)
    else:
        session.add(
            CartItem(
                cart_id=cart.id,
                product_id=product.id,
                quantity=payload.quantity,
                unit_price_snapshot=money(product.price),
            )
        )

    await session.commit()
    return await get_cart(session, user_id)


async def update_cart_item(session: AsyncSession, user_id: int, item_id: int, payload: CartItemUpdate) -> CartRead:
    cart = await _load_cart(session, user_id)
    item = next((cart_item for cart_item in cart.items if cart_item.id == item_id), None)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")

    product = await _get_product(session, item.product_id)
    if payload.quantity > product.inventory:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Requested quantity exceeds inventory.")

    item.quantity = payload.quantity
    item.unit_price_snapshot = money(product.price)
    await session.commit()
    return await get_cart(session, user_id)


async def remove_cart_item(session: AsyncSession, user_id: int, item_id: int) -> CartRead:
    cart = await _load_cart(session, user_id)
    item = next((cart_item for cart_item in cart.items if cart_item.id == item_id), None)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")

    await session.delete(item)
    await session.commit()
    return await get_cart(session, user_id)


async def clear_cart(session: AsyncSession, user_id: int) -> CartRead:
    cart = await _load_cart(session, user_id)
    for item in list(cart.items):
        await session.delete(item)
    await session.commit()
    return await get_cart(session, user_id)
