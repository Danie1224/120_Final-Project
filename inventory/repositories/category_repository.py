"""Category repository: abstract interface + Django ORM implementation."""
from abc import abstractmethod
from typing import Any, Optional

from django.db.models import Count

from ..models import Category
from .base import BaseRepository, DjangoRepository


class CategoryRepository(BaseRepository[Any]):
    """Contract for storing and retrieving product categories."""

    @abstractmethod
    def get_by_name(self, name: str) -> Optional[Any]:
        """Return the category with this exact name, or ``None``."""

    @abstractmethod
    def count(self) -> int:
        """Total number of categories."""


class DjangoCategoryRepository(DjangoRepository[Category], CategoryRepository):
    model = Category

    def get_queryset(self):
        # Each category carries its product count for the list page.
        return Category.objects.annotate(product_count=Count("products")).order_by("name")

    def get_by_name(self, name: str) -> Optional[Category]:
        return Category.objects.filter(name__iexact=name).first()
