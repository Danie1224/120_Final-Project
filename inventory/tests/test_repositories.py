"""Integration tests: the Django repositories against a real database."""
from decimal import Decimal

from django.test import TestCase

from inventory.constants import STOCK_IN, STOCK_OUT
from inventory.repositories import (
    DjangoCategoryRepository,
    DjangoProductRepository,
    DjangoSupplierRepository,
    DjangoTransactionRepository,
)
from inventory.services import InsufficientStockError, get_inventory_service


class RepositoryTestBase(TestCase):
    def setUp(self):
        self.categories = DjangoCategoryRepository()
        self.suppliers = DjangoSupplierRepository()
        self.products = DjangoProductRepository()
        self.transactions = DjangoTransactionRepository()
        self.cat = self.categories.add({"name": "Storage"})
        self.cat2 = self.categories.add({"name": "Networking"})
        self.sup = self.suppliers.add({"name": "TechHub", "email": "a@b.com"})

    def make_product(self, sku, name, qty=0, reorder=5, price="100.00", category=None):
        return self.products.add({
            "sku": sku, "name": name, "category": category or self.cat, "supplier": self.sup,
            "unit_price": Decimal(price), "quantity": qty, "reorder_level": reorder,
        })


class CategoryAndSupplierRepositoryTests(RepositoryTestBase):
    def test_crud(self):
        fetched = self.categories.get_by_id(self.cat.id)
        self.assertEqual(fetched.name, "Storage")
        self.categories.update(fetched, {"description": "Disks"})
        self.assertEqual(self.categories.get_by_id(self.cat.id).description, "Disks")
        self.assertEqual(self.categories.count(), 2)
        self.categories.delete(self.cat2)
        self.assertIsNone(self.categories.get_by_id(self.cat2.id))

    def test_get_all_annotates_product_count(self):
        self.make_product("A", "Alpha")
        counts = {c.name: c.product_count for c in self.categories.get_all()}
        self.assertEqual(counts, {"Networking": 0, "Storage": 1})

    def test_get_by_name_is_case_insensitive(self):
        self.assertEqual(self.categories.get_by_name("storage"), self.cat)
        self.assertEqual(self.suppliers.get_by_name("techhub"), self.sup)


class ProductRepositoryTests(RepositoryTestBase):
    def setUp(self):
        super().setUp()
        self.ssd = self.make_product("SSD-1", "Samsung SSD", qty=20, reorder=5, price="3000.00")
        self.hdd = self.make_product("HDD-1", "WD HDD", qty=2, reorder=5, price="2500.50")
        self.router = self.make_product("RT-1", "Router", qty=5, reorder=5, price="1000.00", category=self.cat2)

    def test_search_by_name_and_sku(self):
        self.assertEqual([p.sku for p in self.products.search("samsung")], ["SSD-1"])
        self.assertEqual([p.sku for p in self.products.search("hdd-")], ["HDD-1"])

    def test_search_filters_category_and_low_stock(self):
        self.assertEqual({p.sku for p in self.products.search(category_id=self.cat2.id)}, {"RT-1"})
        self.assertEqual({p.sku for p in self.products.search(low_stock_only=True)}, {"HDD-1", "RT-1"})

    def test_get_low_stock_includes_items_at_reorder_level(self):
        self.assertEqual([p.sku for p in self.products.get_low_stock()], ["HDD-1", "RT-1"])

    def test_total_stock_value(self):
        # 20*3000 + 2*2500.50 + 5*1000 = 70001.00
        self.assertEqual(self.products.total_stock_value(), Decimal("70001.00"))

    def test_count_by_category_and_get_by_sku(self):
        self.assertEqual(self.products.count_by_category(self.cat.id), 2)
        self.assertEqual(self.products.get_by_sku("rt-1"), self.router)

    def test_stock_by_category(self):
        # Storage: 20 + 2, Networking: 5
        self.assertEqual(self.products.stock_by_category(), [
            {"category": "Storage", "quantity": 22},
            {"category": "Networking", "quantity": 5},
        ])

    def test_get_for_update_returns_product(self):
        from django.db import transaction
        with transaction.atomic():
            self.assertEqual(self.products.get_for_update(self.ssd.id).quantity, 20)


class TransactionRepositoryTests(RepositoryTestBase):
    def setUp(self):
        super().setUp()
        self.p1 = self.make_product("P1", "One")
        self.p2 = self.make_product("P2", "Two")
        self.t1 = self.transactions.add({"product": self.p1, "transaction_type": STOCK_IN, "quantity": 5, "balance_after": 5})
        self.t2 = self.transactions.add({"product": self.p2, "transaction_type": STOCK_IN, "quantity": 3, "balance_after": 3})
        self.t3 = self.transactions.add({"product": self.p1, "transaction_type": STOCK_OUT, "quantity": 1, "balance_after": 4})

    def test_get_recent_newest_first(self):
        self.assertEqual(list(self.transactions.get_recent(2)), [self.t3, self.t2])

    def test_daily_totals_last_7_days(self):
        from datetime import timedelta

        from django.utils import timezone

        from inventory.models import StockTransaction

        # move t2 (IN 3) to 2 days ago and add one older than the window
        StockTransaction.objects.filter(pk=self.t2.pk).update(created_at=timezone.now() - timedelta(days=2))
        old = self.transactions.add({"product": self.p1, "transaction_type": STOCK_IN, "quantity": 50, "balance_after": 54})
        StockTransaction.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=30))

        rows = self.transactions.daily_totals(days=7)
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[-1]["date"], timezone.localdate())
        self.assertEqual((rows[-1]["stock_in"], rows[-1]["stock_out"]), (5, 1))   # t1 + t3 today
        self.assertEqual((rows[-3]["stock_in"], rows[-3]["stock_out"]), (3, 0))   # t2
        self.assertEqual(sum(r["stock_in"] for r in rows), 8)                      # 30-day-old excluded

    def test_filter_by_product_and_type(self):
        self.assertEqual(list(self.transactions.filter(product_id=self.p1.id)), [self.t3, self.t1])
        self.assertEqual(list(self.transactions.filter(transaction_type=STOCK_IN)), [self.t2, self.t1])
        self.assertEqual(list(self.transactions.filter(product_id=self.p1.id, transaction_type=STOCK_OUT)), [self.t3])


class ServiceWithDjangoRepositoriesTests(RepositoryTestBase):
    """End-to-end: the real wiring from get_inventory_service()."""

    def test_stock_movements_persist(self):
        service = get_inventory_service()
        product = self.make_product("X1", "Thing")
        service.record_stock_in(product.id, 10)
        service.record_stock_out(product.id, 4)
        self.assertEqual(self.products.get_by_id(product.id).quantity, 6)
        with self.assertRaises(InsufficientStockError):
            service.record_stock_out(product.id, 7)
        self.assertEqual(self.products.get_by_id(product.id).quantity, 6)
        self.assertEqual(self.transactions.filter(product_id=product.id).count(), 2)
