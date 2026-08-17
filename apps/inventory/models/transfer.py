from decimal import Decimal
from django.db import models
from django.conf import settings
from apps.common.models.base import TenantAwareModel


class TransferStatus(models.TextChoices):
    REQUESTED = "REQUESTED", "Requested"
    APPROVED = "APPROVED", "Approved for Transfer"
    SHIPPED = "SHIPPED", "In-Transit (Shipped)"
    COMPLETED = "COMPLETED", "Completed (Received)"
    DISCREPANCY = "DISCREPANCY", "Arrival Discrepancy (Loss Flagged)"
    CANCELLED = "CANCELLED", "Cancelled"


class TransferOrder(TenantAwareModel):
    transfer_number = models.CharField(max_length=100, db_index=True)
    source_branch = models.ForeignKey(
        "organization.Branch",
        on_delete=models.PROTECT,
        related_name="outgoing_transfers"
    )
    destination_branch = models.ForeignKey(
        "organization.Branch",
        on_delete=models.PROTECT,
        related_name="incoming_transfers"
    )
    status = models.CharField(
        max_length=30,
        choices=TransferStatus.choices,
        default=TransferStatus.REQUESTED,
        db_index=True
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="requested_transfers"
    )
    shipped_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="shipped_transfers"
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="received_transfers"
    )
    shipped_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta(TenantAwareModel.Meta):
        unique_together = [("tenant", "transfer_number")]

    def __str__(self):
        return f"Transfer #{self.transfer_number}: {self.source_branch.name} -> {self.destination_branch.name} ({self.status})"


class TransferLine(TenantAwareModel):
    transfer_order = models.ForeignKey(TransferOrder, on_delete=models.CASCADE, related_name="lines")
    item = models.ForeignKey("inventory.Item", on_delete=models.PROTECT, related_name="transfer_lines")
    requested_quantity = models.DecimalField(max_digits=12, decimal_places=3)
    shipped_quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.000"))
    received_quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.000"))
    variance_quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.000"), help_text="Shortage / loss on arrival.")
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"), help_text="Unit cost in NGN.")
    notes = models.CharField(max_length=255, blank=True, default="")

    def save(self, *args, **kwargs):
        if self.shipped_quantity > Decimal("0.000") and self.received_quantity >= Decimal("0.000"):
            self.variance_quantity = max(Decimal("0.000"), self.shipped_quantity - self.received_quantity)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Line #{self.id}: {self.item.name} Req: {self.requested_quantity}, Ship: {self.shipped_quantity}, Recv: {self.received_quantity}"
