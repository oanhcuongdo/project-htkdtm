import asyncio
import os

from sqlalchemy.future import select

from app.core.database import async_session_factory
from app.core.security import hash_password
from app.models.quota import Quota
from app.models.user import User


async def init_db() -> None:
    admin_email = os.environ.get("ADMIN_EMAIL", "admin@learninghub.com").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "").strip()
    if not admin_email or "@" not in admin_email or admin_email.startswith("CHANGE_ME"):
        raise ValueError("Set a valid ADMIN_EMAIL in src/.env before initializing or recovering the admin account.")
    if not admin_password or admin_password.startswith("CHANGE_ME"):
        raise ValueError(
            "Set a real ADMIN_PASSWORD in src/.env before initializing or recovering the admin account."
        )

    async with async_session_factory() as session:
        result = await session.execute(select(User).filter_by(email=admin_email))
        admin_user = result.scalars().first()

        if not admin_user:
            admin_user = User(
                email=admin_email,
                full_name="System Administrator",
                role="admin",
                is_active=True,
            )
            session.add(admin_user)
            await session.flush()

        # This explicit command also recovers an existing admin account whose
        # password was lost or whose role was changed.
        admin_user.password_hash = hash_password(admin_password)
        admin_user.role = "admin"
        admin_user.is_active = True

        quota_result = await session.execute(select(Quota).where(Quota.user_id == admin_user.id))
        if quota_result.scalar_one_or_none() is None:
            session.add(
                Quota(
                    user_id=admin_user.id,
                    storage_limit_mb=10240,
                    storage_used_mb=0,
                    video_limit=50,
                    video_used=0,
                    token_limit=2000000,
                    token_used=0,
                )
            )

        await session.commit()
        print("Admin account initialized or recovered successfully.")

if __name__ == "__main__":
    asyncio.run(init_db())
