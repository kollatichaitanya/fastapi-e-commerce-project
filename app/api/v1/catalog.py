from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_admin, get_db
from app.models.catalog import Category, Product
from app.schemas.catalog import CategoryCreate, CategoryRead, ProductCreate, ProductRead, ProductUpdate
from app.services.catalog import create_category, create_product, get_product_or_404, update_product

router = APIRouter(prefix="/catalog", tags=["catalog"])


@router.get("/categories", response_model=list[CategoryRead])
async def list_categories(
    session: AsyncSession = Depends(get_db),
    include_inactive: bool = False,
) -> list[Category]:
    stmt = select(Category).order_by(Category.name.asc())
    if not include_inactive:
        stmt = stmt.where(Category.is_active.is_(True))
    categories = await session.scalars(stmt)
    return list(categories.all())


@router.post("/categories", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category_endpoint(
    payload: CategoryCreate,
    session: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
) -> Category:
    return await create_category(session, payload)


@router.get("/products", response_model=list[ProductRead])
async def list_products(
    session: AsyncSession = Depends(get_db),
    q: str | None = None,
    category_slug: str | None = None,
    min_price: float | None = Query(default=None, ge=0),
    max_price: float | None = Query(default=None, ge=0),
    in_stock: bool = False,
    include_inactive: bool = False,
    sort_by: Literal["created_at", "name", "price", "inventory"] = "created_at",
    sort_dir: Literal["asc", "desc"] = "desc",
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[Product]:
    stmt = select(Product).options(selectinload(Product.category), selectinload(Product.images))

    if not include_inactive:
        stmt = stmt.where(Product.is_active.is_(True))
    if q:
        pattern = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Product.name).like(pattern),
                func.lower(Product.description).like(pattern),
                func.lower(Product.sku).like(pattern),
            )
        )
    if category_slug:
        stmt = stmt.join(Product.category).where(Category.slug == category_slug)
    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)
    if in_stock:
        stmt = stmt.where(Product.inventory > 0)

    sort_map = {
        "created_at": Product.created_at,
        "name": Product.name,
        "price": Product.price,
        "inventory": Product.inventory,
    }
    sort_column = sort_map[sort_by]
    stmt = stmt.order_by(desc(sort_column) if sort_dir == "desc" else asc(sort_column)).limit(limit).offset(offset)
    products = await session.scalars(stmt)
    return list(products.all())


@router.get("/products/{product_id}", response_model=ProductRead)
async def get_product(product_id: int, session: AsyncSession = Depends(get_db)) -> Product:
    return await get_product_or_404(session, product_id)


@router.post("/products", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product_endpoint(
    payload: ProductCreate,
    session: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
) -> Product:
    return await create_product(session, payload)


@router.patch("/products/{product_id}", response_model=ProductRead)
async def update_product_endpoint(
    product_id: int,
    payload: ProductUpdate,
    session: AsyncSession = Depends(get_db),
    _=Depends(get_current_admin),
) -> Product:
    product = await get_product_or_404(session, product_id)
    return await update_product(session, product, payload)

