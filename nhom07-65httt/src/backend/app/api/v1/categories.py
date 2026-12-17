"""Category API endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import RedisCache
from app.core.config import settings
from app.dependencies.auth import get_current_user, require_admin
from app.dependencies.db import get_db
from app.models.user import User
from app.repositories.category_repo import CategoryRepository
from app.schemas import (
    CategoryCreate,
    CategoryResponse,
    CategoryTreeResponse,
    CategoryUpdate,
)
from app.services.category_service import CategoryService

router = APIRouter()


def _to_response(category) -> CategoryResponse:
    return CategoryResponse(
        id=category.id,
        name=category.name,
        slug=category.slug,
        description=category.description,
        icon=category.icon,
        image_url=category.image_url,
        parent_id=category.parent_id,
        created_at=category.created_at,
    )


def _to_tree_response(categories) -> list[CategoryTreeResponse]:
    """Build a category tree from flat rows without triggering async lazy loads."""
    nodes = {
        category.id: CategoryTreeResponse(
            id=category.id,
            name=category.name,
            slug=category.slug,
            description=category.description,
            icon=category.icon,
            image_url=category.image_url,
            parent_id=category.parent_id,
            children=[],
        )
        for category in categories
    }
    roots = []
    for category in categories:
        node = nodes[category.id]
        parent = nodes.get(category.parent_id)
        if parent is not None and parent.id != node.id:
            parent.children.append(node)
        else:
            roots.append(node)
    return roots


@router.get("", response_model=list[CategoryResponse])
async def list_categories(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CategoryResponse]:
    """List all categories."""
    repo = CategoryRepository(db)
    service = CategoryService(repo)
    categories = await service.get_all()
    return [_to_response(c) for c in categories]


@router.get("/tree", response_model=list[CategoryTreeResponse])
async def get_category_tree(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[CategoryTreeResponse]:
    """Get category tree structure."""
    cache = RedisCache()
    cache_key = RedisCache.cache_key_categories_tree()
    cached = await cache.get(cache_key)
    if cached:
        return [CategoryTreeResponse(**c) for c in cached]

    repo = CategoryRepository(db)
    service = CategoryService(repo)
    categories = await service.get_tree()
    response = _to_tree_response(categories)
    await cache.set(cache_key, [r.model_dump(mode="json") for r in response], ttl=settings.REDIS_CACHE_TTL_CATEGORIES)
    return response


@router.get("/{category_id}", response_model=CategoryResponse)
async def get_category(
    category_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CategoryResponse:
    """Get a category by ID."""
    repo = CategoryRepository(db)
    service = CategoryService(repo)
    category = await service.get_by_id(category_id)
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return _to_response(category)


@router.post("", response_model=CategoryResponse, status_code=201)
async def create_category(
    payload: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> CategoryResponse:
    """Create a new category. Admin only."""
    repo = CategoryRepository(db)
    service = CategoryService(repo)

    if await service.get_by_slug(payload.slug):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Đường dẫn danh mục đã tồn tại")
    if await repo.get_by_name(payload.name.strip()):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tên danh mục đã tồn tại")
    if payload.parent_id and not await service.get_by_id(payload.parent_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Danh mục cha không tồn tại")

    try:
        category = await service.create(
            name=payload.name.strip(),
            slug=payload.slug.strip(),
            description=payload.description,
            icon=payload.icon,
            image_url=payload.image_url,
            parent_id=payload.parent_id,
        )
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tên hoặc đường dẫn danh mục đã được sử dụng",
        ) from exc
    await RedisCache().delete_pattern("cache:categories:*")
    return _to_response(category)


@router.put("/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: UUID,
    payload: CategoryUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> CategoryResponse:
    """Update a category. Admin only."""
    repo = CategoryRepository(db)
    service = CategoryService(repo)

    category = await service.update(
        category_id=category_id,
        name=payload.name,
        description=payload.description,
        icon=payload.icon,
        image_url=payload.image_url,
        update_image_url="image_url" in payload.model_fields_set,
    )
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    await RedisCache().delete_pattern("cache:categories:*")
    return _to_response(category)


@router.delete("/{category_id}", status_code=204)
async def delete_category(
    category_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> None:
    """Delete a category. Admin only."""
    repo = CategoryRepository(db)
    service = CategoryService(repo)
    await service.delete(category_id)
    await RedisCache().delete_pattern("cache:categories:*")
