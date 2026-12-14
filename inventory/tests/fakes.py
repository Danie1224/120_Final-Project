"""
In-memory FAKE repositories.

They implement the same abstract interfaces as the Django repositories but
store plain Python objects in dictionaries. Injecting them into
InventoryService proves the business logic does not depend on the Django ORM.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import count
from types import SimpleNamespace

from inventory.repositories.category_repository import CategoryRepository
from inventory.repositories.product_repository import ProductRepository
from inventory.repositories.supplier_repository import SupplierRepository
from inventory.repositories.transaction_repository import TransactionRepository


class InMemoryRepository:
    """Generic dict-backed implementation of the BaseRepository methods."""

    def __init__(self):
        self._items = {}
        self._ids = count(1)

    def get_by_id(self, entity_id):
        return self._items.get(entity_id)

    def get_all(self):
        return list(self._items.values())

    def add(self, data):
        entity = SimpleNamespace(id=next(self._ids), **data)
        entity.pk = entity.id
        self._prepare(entity)
        self._items[entity.id] = entity
        return entity

    def _prepare(self, entity):
        """Hook for entity-specific defaults."""

    def update(self, entity, data):
        for key, value in data.items():
            setattr(entity, key, value)
        return entity

    def delete(self, entity):
        self._items.pop(entity.id, None)

    def count(self):
        return len(self._items)

    def get_by_name(self, name):
        return next((e for e in self._items.values() if e.name.lower() == name.lower()), None)


class FakeCategoryRepository(InMemoryRepository, CategoryRepository):
    pass


class FakeSupplierRepository(InMemoryRepository, SupplierRepository):
    pass


class FakeProductRepository(InMemoryRepository, ProductRepository):
    def _prepare(self, entity):
        entity.quantity = getattr(entity, "quantity", 0)
        entity.reorder_level = getattr(entity, "reorder_level", 10)
        entity.unit_price = Decimal(getattr(entity, "unit_price", 0))

    def search(self, query="", category_id=None, low_stock_only=False):
        result = self.get_all()
        if query:
            q = query.lower()
            result = [p for p in result if q in p.name.lower() or q in p.sku.lower()]
        if category_id:
            result = [p for p in result if p.category.id == category_id]
        if low_stock_only:
            result = [p for p in result if p.quantity <= p.reorder_level]
        return result

    def get_low_stock(self):
        return [p for p in self.get_all() if p.quantity <= p.reorder_level]

    def total_stock_value(self):
        return sum((p.unit_price * p.quantity for p in self.get_all()), Decimal("0.00"))

    def get_for_update(self, product_id):
        return self.get_by_id(product_id)

    def get_by_sku(self, sku):
        return next((p for p in self.get_all() if p.sku.lower() == sku.lower()), None)

    def count_by_category(self, category_id):
        return sum(1 for p in self.get_all() if p.category.id == category_id)

    def stock_by_category(self):
        totals = defaultdict(int)
        for p in self.get_all():
            totals[p.category.name] += p.quantity
        rows = [{"category": name, "quantity": qty} for name, qty in totals.items()]
        return sorted(rows, key=lambda r: (-r["quantity"], r["category"]))


class FakeTransactionRepository(InMemoryRepository, TransactionRepository):
    def _prepare(self, entity):
        entity.created_at = getattr(entity, "created_at", None) or datetime.now()

    def daily_totals(self, days=7):
        start = date.today() - timedelta(days=days - 1)
        result = []
        for offset in range(days):
            day = start + timedelta(days=offset)
            moves = [t for t in self.get_all() if t.created_at.date() == day]
            result.append({
                "date": day,
                "stock_in": sum(t.quantity for t in moves if t.transaction_type == "IN"),
                "stock_out": sum(t.quantity for t in moves if t.transaction_type == "OUT"),
            })
        return result

    def get_recent(self, limit=10):
        return list(reversed(self.get_all()))[:limit]

    def filter(self, product_id=None, transaction_type=None):
        result = list(reversed(self.get_all()))
        if product_id:
            result = [t for t in result if t.product.id == product_id]
        if transaction_type:
            result = [t for t in result if t.transaction_type == transaction_type]
        return result
