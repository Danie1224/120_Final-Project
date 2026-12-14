"""
Forms only validate input. They never save: views pass ``cleaned_data`` to the
InventoryService. Querysets for drop-downs are supplied by the view (which
gets them from the service -> repository), so forms contain no ORM queries.
"""
from django import forms

from .constants import ADJUSTMENT, STOCK_IN, STOCK_OUT, TRANSACTION_TYPE_CHOICES
from .models import Category, Product, Supplier


class BootstrapFormMixin:
    """Adds Bootstrap 5 CSS classes to every widget."""

    def _apply_bootstrap(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css = "form-check-input"
            elif isinstance(widget, forms.Select):
                css = "form-select"
            else:
                css = "form-control"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()

    def add_error(self, field, error):
        super().add_error(field, error)
        # Highlight every field that has an error (Bootstrap's red outline).
        for name in self.errors:
            if name in self.fields:
                attrs = self.fields[name].widget.attrs
                if "is-invalid" not in attrs.get("class", ""):
                    attrs["class"] = f"{attrs.get('class', '')} is-invalid".strip()
                # screen readers: mark invalid and point at the error message
                attrs["aria-invalid"] = "true"
                attrs["aria-describedby"] = f"{self[name].auto_id}_error"


class CategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()


class SupplierForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "contact_person", "phone", "email", "address"]
        widgets = {"address": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap()


class ProductForm(BootstrapFormMixin, forms.ModelForm):
    """Product details. ``quantity`` is intentionally NOT a field: stock only
    changes through stock transactions. On create, an optional opening stock
    is recorded as a Stock In transaction."""

    opening_stock = forms.IntegerField(
        min_value=0, required=False, initial=0, help_text="Recorded as a Stock In transaction."
    )

    class Meta:
        model = Product
        fields = ["sku", "name", "description", "category", "supplier", "unit_price", "reorder_level"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}
        labels = {"unit_price": "Unit price (₱)"}

    def __init__(self, *args, categories=None, suppliers=None, include_opening_stock=False, **kwargs):
        super().__init__(*args, **kwargs)
        if categories is not None:
            self.fields["category"].queryset = categories
        if suppliers is not None:
            self.fields["supplier"].queryset = suppliers
        if not include_opening_stock:
            del self.fields["opening_stock"]
        self._apply_bootstrap()

    def clean_opening_stock(self):
        return self.cleaned_data.get("opening_stock") or 0


class StockTransactionForm(BootstrapFormMixin, forms.Form):
    product = forms.ModelChoiceField(queryset=None)
    transaction_type = forms.ChoiceField(label="Type", choices=TRANSACTION_TYPE_CHOICES)
    quantity = forms.IntegerField(
        help_text="Stock In / Stock Out: a positive number. Adjustment: use a negative number to reduce stock."
    )
    remarks = forms.CharField(max_length=255, required=False)

    def __init__(self, *args, products=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["product"].queryset = products
        self._apply_bootstrap()

    def clean(self):
        cleaned = super().clean()
        ttype, qty = cleaned.get("transaction_type"), cleaned.get("quantity")
        if qty is None:
            return cleaned
        if ttype in (STOCK_IN, STOCK_OUT) and qty <= 0:
            self.add_error("quantity", "Quantity must be greater than zero.")
        elif ttype == ADJUSTMENT and qty == 0:
            self.add_error("quantity", "Adjustment quantity cannot be zero.")
        return cleaned
