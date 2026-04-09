from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_admin, get_db
from app.models.catalog import Coupon, Product
from app.models.enums import OrderStatus, PaymentStatus
from app.models.order import Order, OrderItem, Payment
from app.models.user import User
from app.schemas.admin import DashboardMetrics, TopProduct
from app.schemas.catalog import CouponCreate, CouponRead
from app.schemas.order import OrderRead, OrderStatusUpdate
from app.services.catalog import create_coupon
from app.utils.money import money

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/dashboard", response_model=DashboardMetrics)
async def get_dashboard(
    session: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
) -> DashboardMetrics:
    total_users = int((await session.scalar(select(func.count()).select_from(User))) or 0)
    total_products = int((await session.scalar(select(func.count()).select_from(Product))) or 0)
    total_orders = int((await session.scalar(select(func.count()).select_from(Order))) or 0)
    pending_orders = int(
        (await session.scalar(select(func.count()).select_from(Order).where(Order.status == OrderStatus.PENDING))) or 0
    )
    paid_orders = int(
        (await session.scalar(select(func.count()).select_from(Order).where(Order.payment_status == PaymentStatus.PAID))) or 0
    )
    revenue_total = money(
        (await session.scalar(select(func.coalesce(func.sum(Order.grand_total), 0)).where(Order.payment_status == PaymentStatus.PAID)))
        or 0
    )
    average_order_value = money(
        (await session.scalar(select(func.coalesce(func.avg(Order.grand_total), 0)).where(Order.payment_status == PaymentStatus.PAID)))
        or 0
    )

    top_rows = (
        await session.execute(
            select(
                OrderItem.product_id,
                OrderItem.product_name,
                func.sum(OrderItem.quantity).label("quantity_sold"),
                func.sum(OrderItem.line_total).label("revenue"),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .where(Order.status != OrderStatus.CANCELLED)
            .group_by(OrderItem.product_id, OrderItem.product_name)
            .order_by(func.sum(OrderItem.quantity).desc())
            .limit(5)
        )
    ).all()

    return DashboardMetrics(
        total_users=total_users,
        total_products=total_products,
        total_orders=total_orders,
        pending_orders=pending_orders,
        paid_orders=paid_orders,
        revenue_total=revenue_total,
        average_order_value=average_order_value,
        top_products=[
            TopProduct(
                product_id=row.product_id,
                product_name=row.product_name,
                quantity_sold=int(row.quantity_sold or 0),
                revenue=money(row.revenue or 0),
            )
            for row in top_rows
        ],
    )


@router.get("/orders", response_model=list[OrderRead])
async def list_all_orders(
    session: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
) -> list[Order]:
    orders = await session.scalars(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .order_by(Order.created_at.desc())
    )
    return list(orders.all())


@router.patch("/orders/{order_id}", response_model=OrderRead)
async def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    session: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
) -> Order:
    order = await session.scalar(
        select(Order)
        .options(selectinload(Order.payments), selectinload(Order.items))
        .where(Order.id == order_id)
    )
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    if payload.status is not None:
        order.status = payload.status
    if payload.payment_status is not None:
        order.payment_status = payload.payment_status

    payment = order.payments[0] if order.payments else None
    if payment is None:
        payment = Payment(order_id=order.id, provider="manual", amount=order.grand_total, status=order.payment_status)
        session.add(payment)

    payment.status = order.payment_status
    if payload.transaction_id:
        payment.transaction_id = payload.transaction_id
    if order.payment_status == PaymentStatus.PAID and payment.paid_at is None:
        payment.paid_at = datetime.now(UTC)
        if order.status == OrderStatus.PENDING:
            order.status = OrderStatus.PAID

    await session.commit()
    refreshed_order = await session.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.payments))
        .where(Order.id == order_id)
    )
    return refreshed_order


@router.post("/coupons", response_model=CouponRead, status_code=status.HTTP_201_CREATED)
async def create_coupon_endpoint(
    payload: CouponCreate,
    session: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
) -> Coupon:
    return await create_coupon(session, payload)


@router.get("/coupons", response_model=list[CouponRead])
async def list_coupons(
    session: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
) -> list[Coupon]:
    coupons = await session.scalars(select(Coupon).order_by(Coupon.created_at.desc()))
    return list(coupons.all())

