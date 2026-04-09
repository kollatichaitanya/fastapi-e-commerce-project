import asyncio

from sqlalchemy import select

from app.core.security import hash_password
from app.db.init_db import init_models
from app.db.session import AsyncSessionLocal
from app.models.cart import Cart
from app.models.catalog import Category, Coupon, Product, ProductImage
from app.models.enums import CouponType, UserRole
from app.models.user import User
from app.utils.money import money
from app.utils.text import slugify


async def seed_data() -> None:
    await init_models()

    async with AsyncSessionLocal() as session:
        admin = await session.scalar(select(User).where(User.email == "admin@example.com"))
        if not admin:
            admin = User(
                email="admin@example.com",
                full_name="Admin User",
                hashed_password=hash_password("admin123"),
                role=UserRole.ADMIN,
            )
            session.add(admin)

        customer = await session.scalar(select(User).where(User.email == "customer@example.com"))
        if not customer:
            customer = User(
                email="customer@example.com",
                full_name="Sample Customer",
                hashed_password=hash_password("customer123"),
                role=UserRole.CUSTOMER,
            )
            session.add(customer)
            await session.flush()
            session.add(Cart(user_id=customer.id))

        electronics = await session.scalar(select(Category).where(Category.slug == "electronics"))
        if not electronics:
            electronics = Category(name="Electronics", slug="electronics", description="Devices and accessories")
            session.add(electronics)

        office = await session.scalar(select(Category).where(Category.slug == "home-office"))
        if not office:
            office = Category(name="Home Office", slug="home-office", description="Remote work essentials")
            session.add(office)

        await session.flush()

        demo_products = [
            {
                "name": "AeroBook Pro 14",
                "sku": "AEROBOOK-14",
                "price": "1299.00",
                "inventory": 18,
                "category_id": electronics.id,
                "image_urls": [
                    "https://images.example.com/aerobook-front.jpg",
                    "https://images.example.com/aerobook-side.jpg",
                ],
            },
            {
                "name": "Pulse ANC Headphones",
                "sku": "PULSE-ANC",
                "price": "249.00",
                "inventory": 42,
                "category_id": electronics.id,
                "image_urls": ["https://images.example.com/pulse-headphones.jpg"],
            },
            {
                "name": "Atlas Standing Desk",
                "sku": "ATLAS-DESK",
                "price": "699.00",
                "inventory": 11,
                "category_id": office.id,
                "image_urls": ["https://images.example.com/atlas-desk.jpg"],
            },
        ]

        for item in demo_products:
            existing = await session.scalar(select(Product).where(Product.sku == item["sku"]))
            if existing:
                continue
            session.add(
                Product(
                    name=item["name"],
                    slug=slugify(item["name"]),
                    description=f"Seeded demo product for {item['name']}.",
                    sku=item["sku"],
                    price=money(item["price"]),
                    currency="USD",
                    inventory=item["inventory"],
                    rating=money("4.50"),
                    category_id=item["category_id"],
                    images=[ProductImage(url=url, position=index) for index, url in enumerate(item["image_urls"])],
                )
            )

        coupon = await session.scalar(select(Coupon).where(Coupon.code == "WELCOME10"))
        if not coupon:
            session.add(
                Coupon(
                    code="WELCOME10",
                    description="10 percent off for first orders",
                    discount_type=CouponType.PERCENT,
                    discount_value=money("10"),
                    minimum_order_amount=money("50"),
                    is_active=True,
                )
            )

        await session.commit()


def main() -> None:
    asyncio.run(seed_data())
    print("Seed data inserted successfully.")


if __name__ == "__main__":
    main()

