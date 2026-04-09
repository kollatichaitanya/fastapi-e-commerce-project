from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.cart import CartItemCreate, CartItemUpdate, CartRead
from app.services.cart import add_item_to_cart, clear_cart, get_cart, remove_cart_item, update_cart_item

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=CartRead)
async def read_cart(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CartRead:
    return await get_cart(session, current_user.id)


@router.post("/items", response_model=CartRead, status_code=status.HTTP_201_CREATED)
async def add_cart_item(
    payload: CartItemCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CartRead:
    return await add_item_to_cart(session, current_user.id, payload)


@router.patch("/items/{item_id}", response_model=CartRead)
async def update_cart_item_quantity(
    item_id: int,
    payload: CartItemUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CartRead:
    return await update_cart_item(session, current_user.id, item_id, payload)


@router.delete("/items/{item_id}", response_model=CartRead)
async def delete_cart_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CartRead:
    return await remove_cart_item(session, current_user.id, item_id)


@router.delete("/clear", response_model=CartRead)
async def clear_cart_endpoint(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> CartRead:
    return await clear_cart(session, current_user.id)

