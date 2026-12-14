"""
Seed realistic demo data: categories, suppliers, ~15 products (some below their
reorder level) and stock transactions.

Idempotent: running it again skips anything that already exists (matched by
category/supplier name and product SKU). Data goes through the repositories
and InventoryService, the same path the web UI uses.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from inventory.services import get_inventory_service

CATEGORIES = [
    ("Computer Peripherals", "Keyboards, mice, webcams and other accessories."),
    ("Networking", "Routers, switches, cables and access points."),
    ("Storage", "SSDs, hard drives and flash drives."),
    ("Office Supplies", "Paper, ink and everyday office consumables."),
    ("Components", "Internal PC components such as RAM and power supplies."),
]

SUPPLIERS = [
    {"name": "TechHub Distribution Inc.", "contact_person": "Maria Santos", "phone": "+63 2 8123 4567",
     "email": "sales@techhub.example.com", "address": "Ortigas Center, Pasig City, Metro Manila"},
    {"name": "NetLink Solutions", "contact_person": "Jose Reyes", "phone": "+63 917 555 0142",
     "email": "orders@netlink.example.com", "address": "Cebu IT Park, Lahug, Cebu City"},
    {"name": "Office Depot PH", "contact_person": "Ana Cruz", "phone": "+63 2 8765 4321",
     "email": "support@officedepot.example.com", "address": "Makati Avenue, Makati City"},
]

# sku, name, category, supplier index (or None), unit price, reorder level, stock in, stock out
PRODUCTS = [
    ("KB-LOG-K120", "Logitech K120 USB Keyboard", "Computer Peripherals", 0, "450.00", 10, 40, 12),
    ("MS-LOG-M90", "Logitech M90 Optical Mouse", "Computer Peripherals", 0, "295.00", 15, 60, 52),
    ("WC-HD-1080", "1080p HD Webcam", "Computer Peripherals", 0, "1850.00", 5, 12, 3),
    ("HS-USB-200", "USB Stereo Headset", "Computer Peripherals", 0, "990.00", 8, 10, 4),
    ("RT-TPL-AX1500", "TP-Link Archer AX1500 Router", "Networking", 1, "3299.00", 4, 10, 3),
    ("SW-8P-GIGA", "8-Port Gigabit Switch", "Networking", 1, "1450.00", 5, 6, 3),
    ("CB-CAT6-305", "Cat6 UTP Cable Box (305m)", "Networking", 1, "5600.00", 2, 5, 1),
    ("AP-UBQ-U6L", "Ubiquiti U6 Lite Access Point", "Networking", 1, "6990.00", 3, 4, 2),
    ("SSD-SAM-500", "Samsung 870 EVO 500GB SSD", "Storage", 0, "3450.00", 6, 20, 5),
    ("HDD-WD-1TB", "WD Blue 1TB HDD", "Storage", 0, "2600.00", 5, 8, 6),
    ("FD-SAN-64", "SanDisk 64GB Flash Drive", "Storage", None, "380.00", 20, 100, 35),
    ("PP-A4-500", "A4 Bond Paper (500 sheets)", "Office Supplies", 2, "245.00", 30, 120, 105),
    ("INK-EPS-003", "Epson 003 Ink Bottle (Black)", "Office Supplies", 2, "320.00", 12, 30, 10),
    ("RAM-DDR4-8G", "8GB DDR4 3200MHz RAM", "Components", 0, "1250.00", 10, 25, 9),
    ("PSU-650-BRZ", "650W 80+ Bronze Power Supply", "Components", 0, "2950.00", 4, 3, 0),
]


class Command(BaseCommand):
    help = "Seed the database with sample categories, suppliers, products and stock transactions (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        service = get_inventory_service()
        user = None  # seeded movements are shown as performed by "System"
        created = {"categories": 0, "suppliers": 0, "products": 0}

        categories = {}
        for name, description in CATEGORIES:
            category = service.categories.get_by_name(name)
            if category is None:
                category = service.create_category({"name": name, "description": description})
                created["categories"] += 1
            categories[name] = category

        suppliers = []
        for data in SUPPLIERS:
            supplier = service.suppliers.get_by_name(data["name"])
            if supplier is None:
                supplier = service.create_supplier(data)
                created["suppliers"] += 1
            suppliers.append(supplier)

        for sku, name, cat, sup_idx, price, reorder, qty_in, qty_out in PRODUCTS:
            if service.products.get_by_sku(sku) is not None:
                continue
            product = service.create_product({
                "sku": sku,
                "name": name,
                "description": f"Sample product: {name}.",
                "category": categories[cat],
                "supplier": suppliers[sup_idx] if sup_idx is not None else None,
                "unit_price": Decimal(price),
                "reorder_level": reorder,
            })
            service.record_stock_in(product.id, qty_in, user=user, remarks="Initial delivery")
            if qty_out:
                service.record_stock_out(product.id, qty_out, user=user, remarks="Issued to department")
            created["products"] += 1

        low = len(service.get_low_stock_products())
        self.stdout.write(self.style.SUCCESS(
            f"Seed complete: +{created['categories']} categories, +{created['suppliers']} suppliers, "
            f"+{created['products']} products. Low-stock products: {low}."
        ))
