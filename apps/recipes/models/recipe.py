from decimal import Decimal
from django.db import models
from apps.common.models.base import TenantAwareModel


class Recipe(TenantAwareModel):
    name = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True, default="")
    category = models.ForeignKey(
        "inventory.ItemCategory",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recipes"
    )
    yield_quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        help_text="Standard batch yield quantity (e.g. 5.000 liters of tomato sauce)."
    )
    yield_uom = models.ForeignKey(
        "inventory.UnitOfMeasure",
        on_delete=models.PROTECT,
        related_name="recipe_yields"
    )
    preparation_time_mins = models.PositiveIntegerField(default=0, help_text="Estimated prep/cooking time in minutes.")
    instructions = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta(TenantAwareModel.Meta):
        unique_together = [("tenant", "name")]

    def __str__(self):
        return f"{self.name} (Yield: {self.yield_quantity} {self.yield_uom.symbol})"


class RecipeIngredient(TenantAwareModel):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="ingredients")
    item = models.ForeignKey("inventory.Item", on_delete=models.PROTECT, related_name="used_in_recipes")
    quantity = models.DecimalField(max_digits=12, decimal_places=3, help_text="Required raw ingredient quantity per batch.")
    uom = models.ForeignKey("inventory.UnitOfMeasure", on_delete=models.PROTECT, related_name="recipe_ingredients")
    wastage_percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Expected wastage/trim percentage (e.g. 5.00 for 5%)."
    )

    class Meta(TenantAwareModel.Meta):
        unique_together = [("recipe", "item")]

    def __str__(self):
        return f"{self.recipe.name} -> {self.item.name}: {self.quantity} {self.uom.symbol}"
