"""Category service."""

from uuid import UUID

from app.models.category import Category
from app.repositories.category_repo import CategoryRepository


class CategoryService:
    def __init__(self, repo: CategoryRepository):
        self.repo = repo

    async def create(
        self,
        name: str,
        slug: str,
        description: str | None = None,
        icon: str | None = None,
        image_url: str | None = None,
        parent_id: UUID | None = None,
    ) -> Category:
        category = Category(
            name=name,
            slug=slug,
            description=description,
            icon=icon,
            image_url=image_url,
            parent_id=parent_id,
        )
        return await self.repo.create(category)

    async def get_by_id(self, category_id: UUID) -> Category | None:
        return await self.repo.get_by_id(category_id)

    async def get_by_slug(self, slug: str) -> Category | None:
        return await self.repo.get_by_slug(slug)

    async def get_all(self) -> list[Category]:
        return await self.repo.get_all()

    async def get_tree(self) -> list[Category]:
        # Return flat rows; the API builds the nested response in memory so
        # async SQLAlchemy never attempts a lazy relationship load per node.
        return await self.repo.get_all()

    async def update(
        self,
        category_id: UUID,
        name: str | None = None,
        description: str | None = None,
        icon: str | None = None,
        image_url: str | None = None,
        update_image_url: bool = False,
    ) -> Category | None:
        category = await self.repo.get_by_id(category_id)
        if not category:
            return None

        if name is not None:
            category.name = name
        if description is not None:
            category.description = description
        if icon is not None:
            category.icon = icon
        if update_image_url:
            category.image_url = image_url

        return await self.repo.update(category)

    async def delete(self, category_id: UUID) -> None:
        await self.repo.delete(category_id)
