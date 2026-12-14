"""The seed command creates demo data and is safe to run more than once."""
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from inventory.services import get_inventory_service


class SeedCommandTests(TestCase):
    def test_seed_is_idempotent(self):
        call_command("seed_inventory", stdout=StringIO())
        service = get_inventory_service()
        first = service.get_dashboard_stats()
        tx_count = service.transactions.count()

        self.assertEqual(first.total_products, 15)
        self.assertEqual(first.total_categories, 5)
        self.assertGreater(first.low_stock_count, 0)
        self.assertGreater(first.total_stock_value, 0)

        call_command("seed_inventory", stdout=StringIO())
        second = service.get_dashboard_stats()
        self.assertEqual(second.total_products, 15)
        self.assertEqual(service.transactions.count(), tx_count)
