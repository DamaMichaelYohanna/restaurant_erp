from decimal import Decimal
from django.db import models
from django.conf import settings
from apps.common.models.base import TenantAwareModel


class CostingMethod(models.TextChoices):
    FIFO = "FIFO", "First-In, First-Out (Batch Lot Tracking)"
    STANDARD = "STANDARD", "Standard Costing (High-Volume / Low-Cost Fallback)"


class MovementType(models.TextChoices):
    RECEIPT = "RECEIPT", "PO / GRN Goods Receipt"
    DISPATCH = "DISPATCH", "Inter-Branch Transfer Dispatch"
    WASTE = "WASTE", "Spoilage / Waste Log"
    ADJUSTMENT = "ADJUSTMENT", "Stock Take Adjustment"
    PRODUCTION_CONSUMPTION = "PRODUCTION_CONSUMPTION", "Recipe Kitchen Consumption"
    PRODUCTION_YIELD = "PRODUCTION_YIELD", "Prep Batch Production Yield"
    SALE_DEPLETION = "SALE_DEPLETION", "Sales Order / POS Automated Depletion"


class ItemCategory(TenantAwareModel):
    name = models.CharField(max_length=150)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    description = models.TextField(blank=True, default="")

    class Meta(TenantAwareModel.Meta):
        verbose_name_plural = "Item Categories"
        unique_together = [("tenant", "name")]

    def __str__(self):
        return self.name


class UnitOfMeasure(TenantAwareModel):
    name = models.CharField(max_length=50, help_text="Unit name e.g. Kilogram, Liter, Piece")
    symbol = models.CharField(max_length=20, help_text="Short symbol e.g. kg, L, pcs")

    class Meta(TenantAwareModel.Meta):
        verbose_name_plural = "Units of Measure"
        unique_together = [("tenant", "symbol")]

    def __str__(self):
        return f"{self.name} ({self.symbol})"


class Item(TenantAwareModel):
    sku = models.CharField(max_length=100, db_index=True)
    name = models.CharField(max_length=255, db_index=True)
    category = models.ForeignKey(ItemCategory, on_delete=models.PROTECT, related_name="items")
    uom = models.ForeignKey(UnitOfMeasure, on_delete=models.PROTECT, related_name="items")
    
    costing_method = models.CharField(
        max_length=20,
        choices=CostingMethod.choices,
        default=CostingMethod.FIFO,
        help_text="FIFO uses automated batch tracking; STANDARD uses fixed standard unit cost for high-volume prep items."
    )
    standard_cost = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Standard cost in NGN used if costing_method is STANDARD."
    )
    reorder_level = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=Decimal("0.000"),
        help_text="Minimum threshold to trigger reorder alerts."
    )
    is_active = models.BooleanField(default=True)

    class Meta(TenantAwareModel.Meta):
        unique_together = [("tenant", "sku")]

    def __str__(self):
        return f"[{self.sku}] {self.name}"


class StockLevel(TenantAwareModel):
    """
    Real-time aggregate inventory snapshot per item per branch.
    """
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="stock_levels")
    branch = models.ForeignKey("organization.Branch", on_delete=models.CASCADE, related_name="stock_levels")
    quantity_on_hand = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.000"))
    reserved_quantity = models.DecimalField(max_digits=12, decimal_places=3, default=Decimal("0.000"))

    class Meta(TenantAwareModel.Meta):
        unique_together = [("tenant", "item", "branch")]

    @property
    def available_quantity(self):
        return self.quantity_on_hand - self.reserved_quantity

    def __str__(self):
        return f"{self.item.name} @ {self.branch.name}: {self.quantity_on_hand} {self.item.uom.symbol}"


class StockBatch(TenantAwareModel):
    """
    Batch lot record auto-ingested on GRN receipts or production yield for FIFO tracking.
    """
    batch_number = models.CharField(max_length=100, db_index=True)
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="batches")
    branch = models.ForeignKey("organization.Branch", on_delete=models.CASCADE, related_name="batches")
    grn_item = models.ForeignKey(
        "procurement.GRNItem",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ingested_batches"
    )
    manufactured_date = models.DateField(null=True, blank=True)
    expiry_date = models.DateField(null=True, blank=True, db_index=True)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, help_text="Batch acquisition unit cost in NGN.")
    initial_quantity = models.DecimalField(max_digits=12, decimal_places=3)
    remaining_quantity = models.DecimalField(max_digits=12, decimal_places=3, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta(TenantAwareModel.Meta):
        verbose_name_plural = "Stock Batches"
        ordering = ["created_at"]

    def __str__(self):
        return f"Batch #{self.batch_number} - {self.item.name} (Cost: ₦{self.unit_cost}, Rem: {self.remaining_quantity})"


class StockMovement(TenantAwareModel):
    """
    Immutable ledger entry recording every stock transaction.
    """
    item = models.ForeignKey(Item, on_delete=models.PROTECT, related_name="movements")
    branch = models.ForeignKey("organization.Branch", on_delete=models.PROTECT, related_name="movements")
    batch = models.ForeignKey(StockBatch, on_delete=models.SET_NULL, null=True, blank=True, related_name="movements")
    movement_type = models.CharField(max_length=30, choices=MovementType.choices, db_index=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=3, help_text="Positive for additions, negative for deductions.")
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, help_text="Unit cost in NGN.")
    total_cost = models.DecimalField(max_digits=14, decimal_places=2, help_text="Total valuation in NGN.")
    reference_number = models.CharField(max_length=100, db_index=True, help_text="PO number, GRN number, Batch ID, or Sale ID.")
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements"
    )
    notes = models.TextField(blank=True, default="")

    def __str__(self):
        return f"{self.movement_type} | {self.item.name} | Qty: {self.quantity} | Ref: {self.reference_number}"
