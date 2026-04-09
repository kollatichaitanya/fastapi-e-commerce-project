from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.order import CheckoutRequest, OrderRead
from app.services.orders import create_order_from_cart, get_order_for_user, list_orders_for_user

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("/checkout", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
async def checkout(
    payload: CheckoutRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> OrderRead:
    return await create_order_from_cart(session, current_user, payload)


@router.get("", response_model=list[OrderRead])
async def list_my_orders(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> list[OrderRead]:
    return await list_orders_for_user(session, current_user.id)


@router.get("/{order_id}", response_model=OrderRead)
async def get_my_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> OrderRead:
    return await get_order_for_user(session, current_user.id, order_id)

