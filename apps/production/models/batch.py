from decimal import Decimal
from django.db import models
from django.conf import settings
from apps.common.models.base import TenantAwareModel


class BatchStatus(models.TextChoices):
    PLANNED = "PLANNED", "Planned"
    IN_PROGRESS = "IN_PROGRESS", "In Progress"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class ProductionBatch(TenantAwareModel):
    recipe = models.ForeignKey("recipes.Recipe", on_delete=models.PROTECT, related_name="production_batches")
    branch = models.ForeignKey("organization.Branch", on_delete=models.PROTECT, related_name="production_batches")
    batch_number = models.CharField(max_length=100, db_index=True)
    
    planned_quantity = models.DecimalField(max_digits=12, decimal_places=3, help_text="Planned batch output yield.")
    actual_quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.000"), help_text="Actual produced yield.")
    
    yield_item = models.ForeignKey(
        "inventory.Item",
        on_delete=models.PROTECT,
        related_name="produced_batches",
        help_text="Stock Item representing the resulting prep product (e.g. Batch Tomato Sauce)."
    )
    
    status = models.CharField(max_length=30, choices=BatchStatus.choices, default=BatchStatus.PLANNED, db_index=True)
    total_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), help_text="Total batch production cost in NGN.")
    
    produced_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="produced_batches"
    )
    
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta(TenantAwareModel.Meta):
        unique_together = [("tenant", "batch_number")]

    def __str__(self):
        return f"Production Batch #{self.batch_number} - {self.recipe.name} ({self.status})"
