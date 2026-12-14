from django.contrib import admin

from .models import Category, Product, StockTransaction, Supplier


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "description", "created_at")
    search_fields = ("name",)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "contact_person", "phone", "email")
    search_fields = ("name", "contact_person", "email")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "category", "supplier", "unit_price", "quantity", "reorder_level", "updated_at")
    list_filter = ("category", "supplier")
    search_fields = ("sku", "name")
    readonly_fields = ("quantity", "created_at", "updated_at")


@admin.register(StockTransaction)
class StockTransactionAdmin(admin.ModelAdmin):
    list_display = ("created_at", "product", "transaction_type", "quantity", "balance_after", "performed_by")
    list_filter = ("transaction_type",)
    search_fields = ("product__name", "product__sku", "remarks")
    readonly_fields = ("created_at",)
