"""
Repository layer: the ONLY place in the project that talks to the Django ORM.

Each module exposes an abstract repository (the interface the service depends
on) and a Django implementation (the one wired in at runtime).
"""
from .base import BaseRepository, DjangoRepository
from .category_repository import CategoryRepository, DjangoCategoryRepository
from .product_repository import DjangoProductRepository, ProductRepository
from .supplier_repository import DjangoSupplierRepository, SupplierRepository
from .transaction_repository import DjangoTransactionRepository, TransactionRepository

__all__ = [
    "BaseRepository",
    "DjangoRepository",
    "CategoryRepository",
    "DjangoCategoryRepository",
    "SupplierRepository",
    "DjangoSupplierRepository",
    "ProductRepository",
    "DjangoProductRepository",
    "TransactionRepository",
    "DjangoTransactionRepository",
]
