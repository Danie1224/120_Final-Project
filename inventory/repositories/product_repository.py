"""Product repository: abstract interface + Django ORM implementation."""
from abc import abstractmethod
from decimal import Decimal
from typing import Any, Iterable, Optional

from django.db.models import DecimalField, ExpressionWrapper, F, Q, Sum

from ..models import Product
from .base import BaseRepository, DjangoRepository


class ProductRepository(BaseRepository[Any]):
    """Contract for storing, searching and locking products."""

    @abstractmethod
    def search(self, query: str = "", category_id: Optional[int] = None, low_stock_only: bool = False) -> Iterable[Any]:
        """Products whose name or SKU contains ``query``, optionally filtered."""

    @abstractmethod
    def get_low_stock(self) -> Iterable[Any]:
        """Products whose quantity is at or below their reorder level."""

    @abstractmethod
    def total_stock_value(self) -> Decimal:
        """Sum of ``quantity * unit_price`` over all products."""

    @abstractmethod
    def get_for_update(self, product_id: int) -> Optional[Any]:
        """Fetch a product and lock its row until the current transaction ends."""

    @abstractmethod
    def get_by_sku(self, sku: str) -> Optional[Any]:
        """Return the product with this SKU, or ``None``."""

    @abstractmethod
    def count(self) -> int:
        """Total number of products."""

    @abstractmethod
    def count_by_category(self, category_id: int) -> int:
        """Number of products that belong to the given category."""

    @abstractmethod
    def stock_by_category(self) -> list[dict]:
        """Total quantity on hand per category, largest first:
        ``[{"category": "Storage", "quantity": 120}, ...]``."""


class DjangoProductRepository(DjangoRepository[Product], ProductRepository):
    model = Product

    def get_queryset(self):
        return Product.objects.select_related("category", "supplier").order_by("name")

    def search(self, query: str = "", category_id: Optional[int] = None, low_stock_only: bool = False):
        qs = self.get_queryset()
        if query:
            qs = qs.filter(Q(name__icontains=query) | Q(sku__icontains=query))
        if category_id:
            qs = qs.filter(category_id=category_id)
        if low_stock_only:
            qs = qs.filter(quantity__lte=F("reorder_level"))
        return qs

    def get_low_stock(self):
        return self.get_queryset().filter(quantity__lte=F("reorder_level")).order_by("quantity", "name")

    def total_stock_value(self) -> Decimal:
        value_expr = ExpressionWrapper(
            F("quantity") * F("unit_price"), output_field=DecimalField(max_digits=16, decimal_places=2)
        )
        total = Product.objects.aggregate(total=Sum(value_expr))["total"]
        return Decimal(total or 0).quantize(Decimal("0.01"))

    def get_for_update(self, product_id: int) -> Optional[Product]:
        # SELECT ... FOR UPDATE: must run inside transaction.atomic().
        # No select_related here: PostgreSQL can't lock the nullable side of an outer join.
        return Product.objects.select_for_update().filter(pk=product_id).first()

    def get_by_sku(self, sku: str) -> Optional[Product]:
        return Product.objects.filter(sku__iexact=sku).first()

    def count_by_category(self, category_id: int) -> int:
        return Product.objects.filter(category_id=category_id).count()

    def stock_by_category(self) -> list[dict]:
        rows = (
            Product.objects.values("category__name")
            .annotate(total=Sum("quantity"))
            .order_by("-total", "category__name")
        )
        return [{"category": r["category__name"], "quantity": r["total"] or 0} for r in rows]
