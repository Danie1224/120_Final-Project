"""
Views (presentation layer).

Views handle HTTP only: read the request, validate a form, call the
InventoryService, then render or redirect. They contain NO ORM queries; every
data operation goes through ``get_inventory_service()`` (Repository Pattern).
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import redirect, render

from .constants import TRANSACTION_TYPE_CHOICES, TRANSACTION_TYPE_LABELS
from .forms import CategoryForm, ProductForm, StockTransactionForm, SupplierForm
from .services import (
    CategoryInUseError,
    InventoryError,
    NotFoundError,
    get_inventory_service,
)

PRODUCTS_PER_PAGE = 10
TRANSACTIONS_PER_PAGE = 15


def _get_or_404(getter, entity_id):
    try:
        return getter(entity_id)
    except NotFoundError as exc:
        raise Http404(str(exc)) from exc


def _int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _querystring_without_page(request):
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


# ----------------------------------------------------------------- dashboard
@login_required
def dashboard(request):
    stats = get_inventory_service().get_dashboard_stats()
    return render(request, "inventory/dashboard.html", {"stats": stats})


# ---------------------------------------------------------------- categories
@login_required
def category_list(request):
    categories = get_inventory_service().list_categories()
    return render(request, "inventory/category_list.html", {"categories": categories})


@login_required
def category_create(request):
    form = CategoryForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        category = get_inventory_service().create_category(form.cleaned_data)
        messages.success(request, f'Category "{category.name}" was created.')
        return redirect("inventory:category_list")
    return render(request, "inventory/category_form.html", {"form": form, "title": "Add Category",
                                                    "cancel_url": "inventory:category_list"})


@login_required
def category_update(request, pk):
    service = get_inventory_service()
    category = _get_or_404(service.get_category, pk)
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        category = service.update_category(pk, form.cleaned_data)
        messages.success(request, f'Category "{category.name}" was updated.')
        return redirect("inventory:category_list")
    return render(request, "inventory/category_form.html", {"form": form, "title": f"Edit Category: {category.name}",
                                                    "cancel_url": "inventory:category_list"})


@login_required
def category_delete(request, pk):
    service = get_inventory_service()
    category = _get_or_404(service.get_category, pk)
    if request.method == "POST":
        try:
            service.delete_category(pk)
        except CategoryInUseError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f'Category "{category.name}" was deleted.')
        return redirect("inventory:category_list")
    return render(request, "inventory/confirm_delete.html", {"object": category, "object_type": "category",
                                                              "cancel_url": "inventory:category_list"})


# ----------------------------------------------------------------- suppliers
@login_required
def supplier_list(request):
    suppliers = get_inventory_service().list_suppliers()
    return render(request, "inventory/supplier_list.html", {"suppliers": suppliers})


@login_required
def supplier_create(request):
    form = SupplierForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        supplier = get_inventory_service().create_supplier(form.cleaned_data)
        messages.success(request, f'Supplier "{supplier.name}" was created.')
        return redirect("inventory:supplier_list")
    return render(request, "inventory/supplier_form.html", {"form": form, "title": "Add Supplier",
                                                    "cancel_url": "inventory:supplier_list"})


@login_required
def supplier_update(request, pk):
    service = get_inventory_service()
    supplier = _get_or_404(service.get_supplier, pk)
    form = SupplierForm(request.POST or None, instance=supplier)
    if request.method == "POST" and form.is_valid():
        supplier = service.update_supplier(pk, form.cleaned_data)
        messages.success(request, f'Supplier "{supplier.name}" was updated.')
        return redirect("inventory:supplier_list")
    return render(request, "inventory/supplier_form.html", {"form": form, "title": f"Edit Supplier: {supplier.name}",
                                                    "cancel_url": "inventory:supplier_list"})


@login_required
def supplier_delete(request, pk):
    service = get_inventory_service()
    supplier = _get_or_404(service.get_supplier, pk)
    if request.method == "POST":
        service.delete_supplier(pk)
        messages.success(request, f'Supplier "{supplier.name}" was deleted. Its products now have no supplier.')
        return redirect("inventory:supplier_list")
    return render(request, "inventory/confirm_delete.html", {"object": supplier, "object_type": "supplier",
                                                              "cancel_url": "inventory:supplier_list"})


# ------------------------------------------------------------------ products
@login_required
def product_list(request):
    service = get_inventory_service()
    query = request.GET.get("q", "").strip()
    category_id = _int_or_none(request.GET.get("category"))
    low_only = request.GET.get("low_stock") == "1"

    products = service.search_products(query=query, category_id=category_id, low_stock_only=low_only)
    page = Paginator(products, PRODUCTS_PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "inventory/product_list.html", {
        "page_obj": page,
        "categories": service.list_categories(),
        "query": query,
        "selected_category": category_id,
        "low_only": low_only,
        "querystring": _querystring_without_page(request),
    })


@login_required
def product_detail(request, pk):
    service = get_inventory_service()
    product = _get_or_404(service.get_product, pk)
    return render(request, "inventory/product_detail.html", {
        "product": product,
        "transactions": service.get_product_transactions(pk),
    })


@login_required
def product_create(request):
    service = get_inventory_service()
    form = ProductForm(request.POST or None, categories=service.list_categories(),
                       suppliers=service.list_suppliers(), include_opening_stock=True)
    if request.method == "POST" and form.is_valid():
        data = dict(form.cleaned_data)
        opening_stock = data.pop("opening_stock", 0)
        product = service.create_product(data, opening_stock=opening_stock, user=request.user)
        messages.success(request, f'Product "{product.name}" was created.')
        return redirect("inventory:product_detail", pk=product.pk)
    return render(request, "inventory/product_form.html", {"form": form, "title": "Add Product",
                                                    "cancel_url": "inventory:product_list"})


@login_required
def product_update(request, pk):
    service = get_inventory_service()
    product = _get_or_404(service.get_product, pk)
    form = ProductForm(request.POST or None, instance=product, categories=service.list_categories(),
                       suppliers=service.list_suppliers())
    if request.method == "POST" and form.is_valid():
        product = service.update_product(pk, form.cleaned_data)
        messages.success(request, f'Product "{product.name}" was updated.')
        return redirect("inventory:product_detail", pk=pk)
    return render(request, "inventory/product_form.html", {
        "form": form, "title": f"Edit Product: {product.name}", "cancel_url": "inventory:product_list",
        "note": f"Current quantity: {product.quantity}. Use Stock In / Stock Out / Adjustment to change it.",
    })


@login_required
def product_delete(request, pk):
    service = get_inventory_service()
    product = _get_or_404(service.get_product, pk)
    if request.method == "POST":
        service.delete_product(pk)
        messages.success(request, f'Product "{product.name}" was deleted.')
        return redirect("inventory:product_list")
    return render(request, "inventory/confirm_delete.html", {
        "object": product, "object_type": "product", "cancel_url": "inventory:product_list",
        "warning": "Its stock transaction history will also be deleted.",
    })


# -------------------------------------------------------- stock transactions
@login_required
def transaction_list(request):
    service = get_inventory_service()
    product_id = _int_or_none(request.GET.get("product"))
    ttype = request.GET.get("type") or None
    if ttype not in TRANSACTION_TYPE_LABELS:
        ttype = None
    transactions = service.list_transactions(product_id=product_id, transaction_type=ttype)
    page = Paginator(transactions, TRANSACTIONS_PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "inventory/transaction_list.html", {
        "page_obj": page,
        "products": service.list_products(),
        "type_choices": TRANSACTION_TYPE_CHOICES,
        "selected_product": product_id,
        "selected_type": ttype,
        "querystring": _querystring_without_page(request),
    })


@login_required
def transaction_create(request):
    service = get_inventory_service()
    initial = {}
    if request.GET.get("type") in TRANSACTION_TYPE_LABELS:
        initial["transaction_type"] = request.GET["type"]
    if _int_or_none(request.GET.get("product")):
        initial["product"] = int(request.GET["product"])

    products = service.list_products()
    form = StockTransactionForm(request.POST or None, initial=initial, products=products)
    # current stock per product, shown live next to the product picker
    stock_info = {
        str(p.pk): {"name": p.name, "sku": p.sku, "quantity": p.quantity, "reorder_level": p.reorder_level}
        for p in products
    }
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            txn = service.record_transaction(
                data["transaction_type"], data["product"].pk, data["quantity"],
                user=request.user, remarks=data["remarks"],
            )
        except InventoryError as exc:
            # e.g. InsufficientStockError: show it on the form, nothing is saved.
            form.add_error("quantity", str(exc))
        else:
            product = service.get_product(data["product"].pk)
            messages.success(
                request,
                f"{TRANSACTION_TYPE_LABELS[txn.transaction_type]} of {abs(txn.quantity)} recorded for "
                f"{product.name}. New quantity: {product.quantity}.",
            )
            if service.is_low_stock(product):
                messages.warning(request, f"{product.name} is low on stock (reorder level {product.reorder_level}).")
            next_url = request.POST.get("next")
            if next_url == "product":
                return redirect("inventory:product_detail", pk=product.pk)
            return redirect("inventory:transaction_list")

    title = TRANSACTION_TYPE_LABELS.get(initial.get("transaction_type"), "Record Stock Transaction")
    return render(request, "inventory/transaction_form.html", {
        "form": form, "title": title, "stock_info": stock_info,
        "next": "product" if initial.get("product") else "",
    })
