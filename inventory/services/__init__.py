"""
Service layer + composition root.

``get_inventory_service()`` is the single place where the concrete Django
repositories are wired into ``InventoryService`` (dependency injection).
Views call this function and never construct repositories themselves.
"""
from .exceptions import (
    CategoryInUseError,
    InsufficientStockError,
    InvalidQuantityError,
    InventoryError,
    NotFoundError,
)
from .inventory_service import DashboardStats, InventoryService


def get_inventory_service() -> InventoryService:
    """Build an InventoryService backed by the Django ORM repositories."""
    from django.db import transaction

    from ..repositories import (
        DjangoCategoryRepository,
        DjangoProductRepository,
        DjangoSupplierRepository,
        DjangoTransactionRepository,
    )

    return InventoryService(
        category_repository=DjangoCategoryRepository(),
        supplier_repository=DjangoSupplierRepository(),
        product_repository=DjangoProductRepository(),
        transaction_repository=DjangoTransactionRepository(),
        atomic=transaction.atomic,
    )


__all__ = [
    "InventoryService",
    "DashboardStats",
    "get_inventory_service",
    "InventoryError",
    "NotFoundError",
    "InsufficientStockError",
    "CategoryInUseError",
    "InvalidQuantityError",
]
