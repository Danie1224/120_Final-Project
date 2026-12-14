"""
Unit tests for InventoryService using in-memory FAKE repositories.

SimpleTestCase forbids database access: if the service touched the Django
ORM anywhere, these tests would fail. That proves the business logic is
decoupled from persistence through the Repository Pattern.
"""
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase

from inventory.constants import ADJUSTMENT, STOCK_IN, STOCK_OUT
from inventory.services import (
    CategoryInUseError,
    InsufficientStockError,
    InvalidQuantityError,
    InventoryService,
    NotFoundError,
)

from .fakes import (
    FakeCategoryRepository,
    FakeProductRepository,
    FakeSupplierRepository,
    FakeTransactionRepository,
)


class InventoryServiceTests(SimpleTestCase):
    def setUp(self):
        self.service = InventoryService(
            category_repository=FakeCategoryRepository(),
            supplier_repository=FakeSupplierRepository(),
            product_repository=FakeProductRepository(),
            transaction_repository=FakeTransactionRepository(),
        )
        self.category = self.service.create_category({"name": "Networking", "description": ""})
        self.product = self.service.create_product({
            "sku": "RT-001", "name": "Router", "category": self.category, "supplier": None,
            "unit_price": Decimal("1000.00"), "reorder_level": 5,
        })

    def test_new_product_starts_with_zero_quantity(self):
        self.assertEqual(self.product.quantity, 0)

    def test_stock_in_increases_quantity(self):
        txn = self.service.record_stock_in(self.product.id, 20, remarks="Delivery")
        self.assertEqual(self.product.quantity, 20)
        self.assertEqual(txn.transaction_type, STOCK_IN)
        self.assertEqual(txn.balance_after, 20)

    def test_stock_out_decreases_quantity(self):
        self.service.record_stock_in(self.product.id, 20)
        txn = self.service.record_stock_out(self.product.id, 7)
        self.assertEqual(self.product.quantity, 13)
        self.assertEqual(txn.transaction_type, STOCK_OUT)
        self.assertEqual(txn.quantity, 7)

    def test_stock_out_below_zero_raises_error_and_changes_nothing(self):
        self.service.record_stock_in(self.product.id, 3)
        with self.assertRaises(InsufficientStockError):
            self.service.record_stock_out(self.product.id, 4)
        self.assertEqual(self.product.quantity, 3)
        self.assertEqual(self.service.transactions.count(), 1)  # only the stock in

    def test_adjustment_can_be_negative_but_not_below_zero(self):
        self.service.record_stock_in(self.product.id, 10)
        self.service.record_adjustment(self.product.id, -2, remarks="Damaged")
        self.assertEqual(self.product.quantity, 8)
        with self.assertRaises(InsufficientStockError):
            self.service.record_adjustment(self.product.id, -9)

    def test_invalid_quantities_are_rejected(self):
        with self.assertRaises(InvalidQuantityError):
            self.service.record_stock_in(self.product.id, 0)
        with self.assertRaises(InvalidQuantityError):
            self.service.record_stock_out(self.product.id, -1)
        with self.assertRaises(InvalidQuantityError):
            self.service.record_adjustment(self.product.id, 0)

    def test_record_transaction_dispatches_by_type(self):
        self.service.record_transaction(STOCK_IN, self.product.id, 10)
        self.service.record_transaction(STOCK_OUT, self.product.id, 4)
        self.service.record_transaction(ADJUSTMENT, self.product.id, 1)
        self.assertEqual(self.product.quantity, 7)

    def test_unknown_product_raises_not_found(self):
        with self.assertRaises(NotFoundError):
            self.service.record_stock_in(999, 5)

    def test_low_stock_detection(self):
        other = self.service.create_product({
            "sku": "SW-001", "name": "Switch", "category": self.category, "supplier": None,
            "unit_price": Decimal("500.00"), "reorder_level": 2,
        })
        self.service.record_stock_in(self.product.id, 5)   # 5 <= 5 -> low
        self.service.record_stock_in(other.id, 10)          # 10 > 2 -> ok
        low = self.service.get_low_stock_products()
        self.assertEqual([p.sku for p in low], ["RT-001"])
        self.assertTrue(self.service.is_low_stock(self.product))
        self.assertFalse(self.service.is_low_stock(other))

    def test_category_with_products_cannot_be_deleted(self):
        with self.assertRaises(CategoryInUseError):
            self.service.delete_category(self.category.id)
        self.assertIsNotNone(self.service.categories.get_by_id(self.category.id))

    def test_empty_category_can_be_deleted(self):
        empty = self.service.create_category({"name": "Empty", "description": ""})
        self.service.delete_category(empty.id)
        self.assertIsNone(self.service.categories.get_by_id(empty.id))

    def test_update_product_ignores_quantity(self):
        self.service.record_stock_in(self.product.id, 4)
        self.service.update_product(self.product.id, {"name": "Router X", "quantity": 999})
        self.assertEqual(self.product.name, "Router X")
        self.assertEqual(self.product.quantity, 4)

    def test_opening_stock_is_recorded_as_stock_in(self):
        p = self.service.create_product(
            {"sku": "AP-1", "name": "AP", "category": self.category, "supplier": None,
             "unit_price": Decimal("10.00"), "reorder_level": 1},
            opening_stock=6,
        )
        self.assertEqual(p.quantity, 6)
        self.assertEqual(len(self.service.get_product_transactions(p.id)), 1)

    def test_dashboard_stats(self):
        self.service.record_stock_in(self.product.id, 3)  # 3 x 1000 = 3000, low (<=5)
        stats = self.service.get_dashboard_stats()
        self.assertEqual(stats.total_products, 1)
        self.assertEqual(stats.total_categories, 1)
        self.assertEqual(stats.total_stock_value, Decimal("3000.00"))
        self.assertEqual(stats.low_stock_count, 1)
        self.assertEqual(len(stats.recent_transactions), 1)

    def test_stock_by_category_chart_data(self):
        storage = self.service.create_category({"name": "Storage", "description": ""})
        ssd = self.service.create_product({
            "sku": "SSD-1", "name": "SSD", "category": storage, "supplier": None,
            "unit_price": Decimal("3000.00"), "reorder_level": 2,
        })
        self.service.create_category({"name": "Empty", "description": ""})
        self.service.record_stock_in(self.product.id, 4)   # Networking: 4
        self.service.record_stock_in(ssd.id, 9)            # Storage: 9
        self.assertEqual(self.service.get_stock_by_category(), [
            {"category": "Storage", "quantity": 9},
            {"category": "Networking", "quantity": 4},
        ])

    def test_stock_movement_chart_data_for_last_7_days(self):
        self.service.record_stock_in(self.product.id, 10)
        self.service.record_stock_out(self.product.id, 3)
        self.service.record_adjustment(self.product.id, -1)  # adjustments are not charted
        chart = self.service.get_stock_movement(days=7)
        self.assertEqual(len(chart["labels"]), 7)
        self.assertEqual(chart["labels"][-1], date.today().strftime("%b %d"))
        self.assertEqual(chart["stock_in"], [0, 0, 0, 0, 0, 0, 10])
        self.assertEqual(chart["stock_out"], [0, 0, 0, 0, 0, 0, 3])

    def test_dashboard_includes_chart_data(self):
        self.service.record_stock_in(self.product.id, 2)
        stats = self.service.get_dashboard_stats()
        self.assertEqual(stats.stock_by_category, [{"category": "Networking", "quantity": 2}])
        self.assertEqual(sum(stats.stock_movement["stock_in"]), 2)
