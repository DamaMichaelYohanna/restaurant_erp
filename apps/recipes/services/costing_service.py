from decimal import Decimal
from apps.recipes.models.recipe import Recipe
from apps.inventory.models.stock import CostingMethod, StockBatch


class CostingService:
    """
    Calculates real-time recipe batch and portion costs in NGN based on active FIFO batch unit costs
    or item standard costs.
    """

    @staticmethod
    def calculate_recipe_cost(recipe: Recipe, branch=None) -> dict:
        """
        Returns dynamic cost breakdown in NGN for a single batch of the given recipe.
        """
        total_batch_cost = Decimal("0.00")
        ingredient_breakdown = []

        for ing in recipe.ingredients.select_related("item", "item__uom", "uom").all():
            item = ing.item
            # Calculate effective quantity accounting for wastage
            effective_qty = ing.quantity * (Decimal("1.00") + (ing.wastage_percentage / Decimal("100.00")))
            
            unit_cost = Decimal("0.00")
            if item.costing_method == CostingMethod.STANDARD:
                unit_cost = item.standard_cost
            else:
                # Get latest active batch unit cost for the branch/tenant
                batch_qs = StockBatch.objects.filter(
                    tenant=recipe.tenant,
                    item=item,
                    is_active=True,
                    remaining_quantity__gt=Decimal("0.000")
                )
                if branch:
                    batch_qs = batch_qs.filter(branch=branch)

                latest_batch = batch_qs.order_by("-created_at").first()
                if latest_batch:
                    unit_cost = latest_batch.unit_cost
                else:
                    unit_cost = item.standard_cost

            line_cost = effective_qty * unit_cost
            total_batch_cost += line_cost

            ingredient_breakdown.append({
                "item_id": item.id,
                "item_name": item.name,
                "quantity": ing.quantity,
                "effective_quantity": effective_qty,
                "uom": ing.uom.symbol,
                "unit_cost": unit_cost,
                "line_cost": line_cost,
            })

        unit_portion_cost = (
            total_batch_cost / recipe.yield_quantity
            if recipe.yield_quantity > Decimal("0.000")
            else Decimal("0.00")
        )

        return {
            "recipe_id": recipe.id,
            "recipe_name": recipe.name,
            "yield_quantity": recipe.yield_quantity,
            "yield_uom": recipe.yield_uom.symbol,
            "total_batch_cost": total_batch_cost,
            "unit_portion_cost": unit_portion_cost,
            "currency": "NGN",
            "ingredient_breakdown": ingredient_breakdown,
        }
