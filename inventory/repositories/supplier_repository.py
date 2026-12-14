"""Supplier repository: abstract interface + Django ORM implementation."""
from abc import abstractmethod
from typing import Any, Optional

from django.db.models import Count

from ..models import Supplier
from .base import BaseRepository, DjangoRepository


class SupplierRepository(BaseRepository[Any]):
    """Contract for storing and retrieving suppliers."""

    @abstractmethod
    def get_by_name(self, name: str) -> Optional[Any]:
        """Return the supplier with this exact name, or ``None``."""

    @abstractmethod
    def count(self) -> int:
        """Total number of suppliers."""


class DjangoSupplierRepository(DjangoRepository[Supplier], SupplierRepository):
    model = Supplier

    def get_queryset(self):
        return Supplier.objects.annotate(product_count=Count("products")).order_by("name")

    def get_by_name(self, name: str) -> Optional[Supplier]:
        return Supplier.objects.filter(name__iexact=name).first()
