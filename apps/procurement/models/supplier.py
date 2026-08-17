from decimal import Decimal
from django.db import models
from django.conf import settings
from apps.common.models.base import TenantAwareModel


class POStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    SUBMITTED = "SUBMITTED", "Submitted for Approval"
    APPROVED = "APPROVED", "Approved"
    PARTIALLY_RECEIVED = "PARTIALLY_RECEIVED", "Partially Received"
    FULLY_RECEIVED = "FULLY_RECEIVED", "Fully Received"
    CANCELLED = "CANCELLED", "Cancelled"


class Supplier(TenantAwareModel):
    name = models.CharField(max_length=255, db_index=True)
    code = models.CharField(max_length=50, db_index=True)
    contact_person = models.CharField(max_length=150, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=50, blank=True, default="")
    address = models.TextField(blank=True, default="")
    tax_id = models.CharField(max_length=100, blank=True, default="")
    payment_terms_days = models.IntegerField(default=30, help_text="Credit terms in days.")
    is_active = models.BooleanField(default=True)

    class Meta(TenantAwareModel.Meta):
        unique_together = [("tenant", "code")]

    def __str__(self):
        return f"{self.name} ({self.code})"


class PurchaseOrder(TenantAwareModel):
    po_number = models.CharField(max_length=100, db_index=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchase_orders")
    branch = models.ForeignKey("organization.Branch", on_delete=models.PROTECT, related_name="purchase_orders")
    status = models.CharField(max_length=30, choices=POStatus.choices, default=POStatus.DRAFT, db_index=True)
    order_date = models.DateField()
    expected_delivery_date = models.DateField(null=True, blank=True)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), help_text="Total value in NGN.")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_purchase_orders"
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_purchase_orders"
    )
    notes = models.TextField(blank=True, default="")

    class Meta(TenantAwareModel.Meta):
        unique_together = [("tenant", "po_number")]

    def __str__(self):
        return f"PO #{self.po_number} - {self.supplier.name} (₦{self.total_amount})"


class PurchaseOrderItem(TenantAwareModel):
    po = models.ForeignKey(PurchaseOrder, on_delete=models.CASCADE, related_name="items")
    item = models.ForeignKey("inventory.Item", on_delete=models.PROTECT, related_name="po_items")
    quantity_ordered = models.DecimalField(max_digits=12, decimal_places=3)
    quantity_received = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.000"))
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, help_text="Agreed unit cost in NGN.")
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, help_text="Subtotal in NGN.")

    def save(self, *args, **kwargs):
        self.subtotal = self.quantity_ordered * self.unit_cost
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.item.name} x {self.quantity_ordered} @ ₦{self.unit_cost}"


class GoodsReceivedNote(TenantAwareModel):
    grn_number = models.CharField(max_length=100, db_index=True)
    po = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name="grns")
    branch = models.ForeignKey("organization.Branch", on_delete=models.PROTECT, related_name="grns")
    received_date = models.DateField(db_index=True)
    delivery_note_number = models.CharField(max_length=100, blank=True, default="")
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_grns"
    )
    notes = models.TextField(blank=True, default="")

    class Meta(TenantAwareModel.Meta):
        unique_together = [("tenant", "grn_number")]

    def __str__(self):
        return f"GRN #{self.grn_number} for PO #{self.po.po_number}"


class GRNItem(TenantAwareModel):
    grn = models.ForeignKey(GoodsReceivedNote, on_delete=models.CASCADE, related_name="items")
    po_item = models.ForeignKey(PurchaseOrderItem, on_delete=models.PROTECT, related_name="grn_items")
    item = models.ForeignKey("inventory.Item", on_delete=models.PROTECT, related_name="grn_items")
    quantity_received = models.DecimalField(max_digits=12, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, help_text="Actual unit cost in NGN.")
    batch_number = models.CharField(max_length=100, help_text="Batch ID created or assigned.")
    expiry_date = models.DateField(null=True, blank=True)
    manufactured_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return f"GRN Item: {self.item.name} (Qty: {self.quantity_received}, Batch #{self.batch_number})"
