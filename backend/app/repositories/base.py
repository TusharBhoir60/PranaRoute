"""Base repository with common utilities."""

from typing import Generic, TypeVar, Optional, List
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload

from app.models.base import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    """Base repository with common CRUD operations."""

    def __init__(self, model: type[ModelType], session: AsyncSession):
        self.model = model
        self.session = session

    async def get(self, id: UUID) -> Optional[ModelType]:
        """Get by ID."""
        result = await self.session.execute(select(self.model).where(self.model.id == id))
        return result.scalar_one_or_none()

    async def get_or_404(self, id: UUID) -> ModelType:
        """Get by ID or raise."""
        obj = await self.get(id)
        if not obj:
            from app.core.errors import NotFoundError
            raise NotFoundError(f"{self.model.__name__} not found")
        return obj

    async def list(
        self,
        *,
        offset: int = 0,
        limit: int = 100,
        **filters,
    ) -> List[ModelType]:
        """List with filters."""
        stmt = select(self.model)
        for key, value in filters.items():
            if hasattr(self.model, key):
                stmt = stmt.where(getattr(self.model, key) == value)
        stmt = stmt.offset(offset).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count(self, **filters) -> int:
        """Count with filters."""
        stmt = select(func.count()).select_from(self.model)
        for key, value in filters.items():
            if hasattr(self.model, key):
                stmt = stmt.where(getattr(self.model, key) == value)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def create(self, **kwargs) -> ModelType:
        """Create new object."""
        obj = self.model(**kwargs)
        self.session.add(obj)
        await self.session.flush()
        return obj

    async def update(self, obj: ModelType, **kwargs) -> ModelType:
        """Update object."""
        for key, value in kwargs.items():
            setattr(obj, key, value)
        await self.session.flush()
        return obj

    async def delete(self, obj: ModelType) -> None:
        """Delete object."""
        await self.session.delete(obj)
        await self.session.flush()

    async def lock_for_update(self, id: UUID) -> Optional[ModelType]:
        """Lock row for update (SELECT FOR UPDATE)."""
        result = await self.session.execute(
            select(self.model).where(self.model.id == id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def lock_for_update_nowait(self, id: UUID) -> Optional[ModelType]:
        """Lock row for update with NOWAIT."""
        result = await self.session.execute(
            select(self.model).where(self.model.id == id).with_for_update(nowait=True)
        )
        return result.scalar_one_or_none()