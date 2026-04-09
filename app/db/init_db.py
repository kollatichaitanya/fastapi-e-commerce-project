from sqlalchemy import select

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import AsyncSessionLocal, engine
from app.models.enums import UserRole
from app.models.user import User


async def ensure_initial_admin() -> None:
    settings = get_settings()
    if not settings.initial_admin_email or not settings.initial_admin_password:
        return

    async with AsyncSessionLocal() as session:
        existing_admin = await session.scalar(select(User).where(User.email == settings.initial_admin_email))
        if existing_admin:
            return

        session.add(
            User(
                email=settings.initial_admin_email,
                full_name="Platform Admin",
                hashed_password=hash_password(settings.initial_admin_password),
                role=UserRole.ADMIN,
                is_active=True,
            )
        )
        await session.commit()


async def init_models() -> None:
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    await ensure_initial_admin()

