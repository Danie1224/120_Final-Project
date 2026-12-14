"""
InventoryService: the business-logic layer
==========================================

The service holds every business rule of the system (stock can never go
negative, a category that still has products cannot be deleted, how the
dashboard figures are computed...). It works **only** through the abstract
repository interfaces from ``inventory.repositories``. It never imports a
Django model and never calls ``Model.objects``.

Dependency injection
--------------------
The repositories (and the ``atomic`` unit-of-work factory) are passed into
the constructor instead of being created inside the class:

* in production, ``inventory.services.get_inventory_service()`` injects the
  Django ORM repositories and ``django.db.transaction.atomic``;
* in unit tests, in-memory fake repositories and ``contextlib.nullcontext``
  are injected, so the rules are tested without any database.

This is what makes the Repository Pattern useful: the business logic is
decoupled from the persistence technology.
"""
from contextlib import nullcontext
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, ContextManager, Iterable, Optional

from ..constants import ADJUSTMENT, STOCK_IN, STOCK_OUT, TRANSACTION_TYPE_LABELS
from ..repositories.category_repository import CategoryRepository
from ..repositories.product_repository import ProductRepository
from ..repositories.supplier_repository import SupplierRepository
from ..repositories.transaction_repository import TransactionRepository
from .exceptions import (
    CategoryInUseError,
    InsufficientStockError,
    InvalidQuantityError,
    NotFoundError,
)


@dataclass
class DashboardStats:
    total_products: int
    total_categories: int
    total_suppliers: int
    total_stock_value: Decimal
    low_stock_count: int
    low_stock_products: list = field(default_factory=list)
    recent_transactions: list = field(default_factory=list)
    stock_by_category: list = field(default_factory=list)
    stock_movement: dict = field(default_factory=dict)


class InventoryService:
    """Application/business logic for the inventory system."""

    RECENT_TRANSACTIONS_LIMIT = 10
    CHART_DAYS = 7

    def __init__(
        self,
        category_repository: CategoryRepository,
        supplier_repository: SupplierRepository,
        product_repository: ProductRepository,
        transaction_repository: TransactionRepository,
        atomic: Callable[[], ContextManager] = nullcontext,
    ) -> None:
        self.categories = category_repository
        self.suppliers = supplier_repository
        self.products = product_repository
        self.transactions = transaction_repository
        self._atomic = atomic

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _require(entity: Any, label: str, entity_id: Any) -> Any:
        if entity is None:
            raise NotFoundError(f"{label} #{entity_id} was not found.")
        return entity

    @staticmethod
    def is_low_stock(product: Any) -> bool:
        """Business rule: a product is low on stock at or below its reorder level."""
        return product.quantity <= product.reorder_level

    # --------------------------------------------------------------- categories
    def list_categories(self) -> Iterable[Any]:
        return self.categories.get_all()

    def get_category(self, category_id: int) -> Any:
        return self._require(self.categories.get_by_id(category_id), "Category", category_id)

    def create_category(self, data: dict) -> Any:
        return self.categories.add(dict(data))

    def update_category(self, category_id: int, data: dict) -> Any:
        return self.categories.update(self.get_category(category_id), dict(data))

    def delete_category(self, category_id: int) -> None:
        """Rule: a category that still has products cannot be deleted."""
        category = self.get_category(category_id)
        product_count = self.products.count_by_category(category_id)
        if product_count > 0:
            raise CategoryInUseError(
                f'Cannot delete category "{category.name}": it still has {product_count} '
                f"product(s). Move or delete those products first."
            )
        self.categories.delete(category)

    # ---------------------------------------------------------------- suppliers
    def list_suppliers(self) -> Iterable[Any]:
        return self.suppliers.get_all()

    def get_supplier(self, supplier_id: int) -> Any:
        return self._require(self.suppliers.get_by_id(supplier_id), "Supplier", supplier_id)

    def create_supplier(self, data: dict) -> Any:
        return self.suppliers.add(dict(data))

    def update_supplier(self, supplier_id: int, data: dict) -> Any:
        return self.suppliers.update(self.get_supplier(supplier_id), dict(data))

    def delete_supplier(self, supplier_id: int) -> None:
        self.suppliers.delete(self.get_supplier(supplier_id))

    # ----------------------------------------------------------------- products
    def search_products(self, query: str = "", category_id: Optional[int] = None, low_stock_only: bool = False):
        return self.products.search(query=query.strip(), category_id=category_id, low_stock_only=low_stock_only)

    def list_products(self) -> Iterable[Any]:
        return self.products.get_all()

    def get_product(self, product_id: int) -> Any:
        return self._require(self.products.get_by_id(product_id), "Product", product_id)

    def create_product(self, data: dict, opening_stock: int = 0, user: Any = None) -> Any:
        """Create a product. Quantity always starts at 0; an opening stock is
        recorded as a normal Stock In transaction so it shows in the history."""
        data = {k: v for k, v in data.items() if k != "quantity"}
        with self._atomic():
            product = self.products.add(data)
            if opening_stock:
                self.record_stock_in(product.id, opening_stock, user=user, remarks="Opening stock")
                product = self.get_product(product.id)
        return product

    def update_product(self, product_id: int, data: dict) -> Any:
        """Update product details. Quantity can NOT be edited here: it only
        changes through stock transactions."""
        data = {k: v for k, v in data.items() if k != "quantity"}
        return self.products.update(self.get_product(product_id), data)

    def delete_product(self, product_id: int) -> None:
        self.products.delete(self.get_product(product_id))

    def get_low_stock_products(self) -> list:
        return list(self.products.get_low_stock())

    # ------------------------------------------------------- stock transactions
    def record_stock_in(self, product_id: int, quantity: int, user: Any = None, remarks: str = "") -> Any:
        if quantity <= 0:
            raise InvalidQuantityError("Stock In quantity must be greater than zero.")
        return self._record(product_id, STOCK_IN, quantity, quantity, user, remarks)

    def record_stock_out(self, product_id: int, quantity: int, user: Any = None, remarks: str = "") -> Any:
        if quantity <= 0:
            raise InvalidQuantityError("Stock Out quantity must be greater than zero.")
        return self._record(product_id, STOCK_OUT, quantity, -quantity, user, remarks)

    def record_adjustment(self, product_id: int, quantity_change: int, user: Any = None, remarks: str = "") -> Any:
        """Signed correction (e.g. -2 for damaged items, +3 after a recount)."""
        if quantity_change == 0:
            raise InvalidQuantityError("Adjustment quantity cannot be zero.")
        return self._record(product_id, ADJUSTMENT, quantity_change, quantity_change, user, remarks)

    def record_transaction(self, transaction_type: str, product_id: int, quantity: int, user: Any = None, remarks: str = ""):
        handlers = {
            STOCK_IN: self.record_stock_in,
            STOCK_OUT: self.record_stock_out,
            ADJUSTMENT: self.record_adjustment,
        }
        if transaction_type not in handlers:
            raise InvalidQuantityError(f"Unknown transaction type: {transaction_type}")
        return handlers[transaction_type](product_id, quantity, user=user, remarks=remarks)

    def _record(self, product_id: int, transaction_type: str, quantity: int, delta: int, user: Any, remarks: str):
        """Lock the product row, apply the change and log the movement, all in
        one atomic unit of work, so concurrent requests can't corrupt stock."""
        with self._atomic():
            product = self._require(self.products.get_for_update(product_id), "Product", product_id)
            new_quantity = product.quantity + delta
            if new_quantity < 0:
                label = TRANSACTION_TYPE_LABELS[transaction_type]
                raise InsufficientStockError(
                    f"Insufficient stock for {product.name}: only {product.quantity} available, "
                    f"{label} of {abs(delta)} would leave {new_quantity}."
                )
            self.products.update(product, {"quantity": new_quantity})
            return self.transactions.add(
                {
                    "product": product,
                    "transaction_type": transaction_type,
                    "quantity": quantity,
                    "balance_after": new_quantity,
                    "remarks": remarks or "",
                    "performed_by": user if getattr(user, "is_authenticated", False) else None,
                }
            )

    def list_transactions(self, product_id: Optional[int] = None, transaction_type: Optional[str] = None):
        return self.transactions.filter(product_id=product_id, transaction_type=transaction_type or None)

    def get_product_transactions(self, product_id: int):
        return self.transactions.filter(product_id=product_id)

    # ---------------------------------------------------------------- dashboard
    def get_dashboard_stats(self) -> DashboardStats:
        low_stock = self.get_low_stock_products()
        return DashboardStats(
            total_products=self.products.count(),
            total_categories=self.categories.count(),
            total_suppliers=self.suppliers.count(),
            total_stock_value=self.products.total_stock_value(),
            low_stock_count=len(low_stock),
            low_stock_products=low_stock,
            recent_transactions=list(self.transactions.get_recent(self.RECENT_TRANSACTIONS_LIMIT)),
            stock_by_category=self.get_stock_by_category(),
            stock_movement=self.get_stock_movement(self.CHART_DAYS),
        )

    def get_stock_by_category(self) -> list[dict]:
        """Doughnut-chart data: quantity on hand per category (empty categories skipped)."""
        return [row for row in self.products.stock_by_category() if row["quantity"] > 0]

    def get_stock_movement(self, days: int = 7) -> dict:
        """Bar-chart data: Stock In vs Stock Out per day for the last ``days`` days."""
        rows = self.transactions.daily_totals(days=days)
        return {
            "labels": [row["date"].strftime("%b %d") for row in rows],
            "stock_in": [row["stock_in"] for row in rows],
            "stock_out": [row["stock_out"] for row in rows],
        }
