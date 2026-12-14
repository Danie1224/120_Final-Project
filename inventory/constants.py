"""
Plain-Python constants shared by the models, forms and the service layer.

They live here (not in models.py) so that the service layer can use them
without importing anything from the Django ORM.
"""

STOCK_IN = "IN"
STOCK_OUT = "OUT"
ADJUSTMENT = "ADJ"

TRANSACTION_TYPE_CHOICES = [
    (STOCK_IN, "Stock In"),
    (STOCK_OUT, "Stock Out"),
    (ADJUSTMENT, "Adjustment"),
]

TRANSACTION_TYPE_LABELS = dict(TRANSACTION_TYPE_CHOICES)
