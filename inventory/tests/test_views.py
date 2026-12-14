"""View tests: authentication is required and every page renders."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.repositories import DjangoCategoryRepository, DjangoProductRepository
from inventory.services import get_inventory_service


class ViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("tester", password="pass12345!")
        self.category = DjangoCategoryRepository().add({"name": "Peripherals"})
        self.product = DjangoProductRepository().add({
            "sku": "KB-1", "name": "Keyboard", "category": self.category,
            "unit_price": Decimal("450.00"), "reorder_level": 5,
        })

    def login(self):
        self.client.login(username="tester", password="pass12345!")

    def test_pages_require_login(self):
        for name in ["inventory:dashboard", "inventory:product_list", "inventory:category_list",
                     "inventory:supplier_list", "inventory:transaction_list", "inventory:transaction_create"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn(reverse("login"), response.url)

    def test_login_page_loads(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)

    def test_pages_load_when_logged_in(self):
        self.login()
        urls = [
            reverse("inventory:dashboard"),
            reverse("inventory:product_list"),
            reverse("inventory:product_list") + "?q=key&low_stock=1&category=%d" % self.category.pk,
            reverse("inventory:product_create"),
            reverse("inventory:product_detail", args=[self.product.pk]),
            reverse("inventory:product_update", args=[self.product.pk]),
            reverse("inventory:product_delete", args=[self.product.pk]),
            reverse("inventory:category_list"),
            reverse("inventory:category_create"),
            reverse("inventory:category_update", args=[self.category.pk]),
            reverse("inventory:supplier_list"),
            reverse("inventory:supplier_create"),
            reverse("inventory:transaction_list"),
            reverse("inventory:transaction_list") + "?type=IN&product=%d" % self.product.pk,
            reverse("inventory:transaction_create") + "?type=OUT&product=%d" % self.product.pk,
        ]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_missing_product_returns_404(self):
        self.login()
        self.assertEqual(self.client.get(reverse("inventory:product_detail", args=[9999])).status_code, 404)

    def test_create_category_via_form(self):
        self.login()
        response = self.client.post(reverse("inventory:category_create"), {"name": "Storage", "description": ""}, follow=True)
        self.assertContains(response, 'Category &quot;Storage&quot; was created.')

    def test_cannot_delete_category_with_products(self):
        self.login()
        response = self.client.post(reverse("inventory:category_delete", args=[self.category.pk]), follow=True)
        self.assertContains(response, "Cannot delete category")
        self.assertIsNotNone(DjangoCategoryRepository().get_by_id(self.category.pk))

    def test_stock_in_and_stock_out_via_form(self):
        self.login()
        url = reverse("inventory:transaction_create")
        self.client.post(url, {"product": self.product.pk, "transaction_type": "IN", "quantity": 10})
        self.assertEqual(get_inventory_service().get_product(self.product.pk).quantity, 10)

        response = self.client.post(url, {"product": self.product.pk, "transaction_type": "OUT", "quantity": 11})
        self.assertEqual(response.status_code, 200)  # form re-rendered with error
        self.assertContains(response, "Insufficient stock")
        self.assertEqual(get_inventory_service().get_product(self.product.pk).quantity, 10)

    def test_product_create_with_opening_stock(self):
        self.login()
        response = self.client.post(reverse("inventory:product_create"), {
            "sku": "MS-1", "name": "Mouse", "category": self.category.pk, "supplier": "",
            "unit_price": "295.00", "reorder_level": 3, "opening_stock": 8,
        })
        product = DjangoProductRepository().get_by_sku("MS-1")
        self.assertRedirects(response, reverse("inventory:product_detail", args=[product.pk]))
        self.assertEqual(product.quantity, 8)

    # ---- redesigned UI -------------------------------------------------------
    def test_dashboard_renders_chart_data_and_greeting(self):
        self.login()
        get_inventory_service().record_stock_in(self.product.pk, 7)
        response = self.client.get(reverse("inventory:dashboard"))
        self.assertContains(response, 'id="stock-by-category-data"')
        self.assertContains(response, 'id="stock-movement-data"')
        self.assertContains(response, '"category": "Peripherals", "quantity": 7')
        self.assertContains(response, ", tester")          # "Good morning, tester"
        self.assertContains(response, "inventory/css/app.css")

    def test_list_pages_use_delete_modal(self):
        self.login()
        response = self.client.get(reverse("inventory:product_list"))
        self.assertContains(response, 'id="deleteModal"')
        self.assertContains(response, 'data-delete-url="%s"' % reverse("inventory:product_delete", args=[self.product.pk]))

    def test_transaction_form_exposes_current_stock(self):
        self.login()
        response = self.client.get(reverse("inventory:transaction_create") + "?product=%d" % self.product.pk)
        self.assertContains(response, 'id="stock-info"')
        self.assertContains(response, '"quantity": 0')

    def test_custom_404_page(self):
        self.login()
        response = self.client.get("/does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Page not found", status_code=404)

    def test_login_page_is_redesigned(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, "StockWise Inventory")
        self.assertContains(response, 'data-password-toggle="id_password"')
