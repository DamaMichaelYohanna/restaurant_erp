from decimal import Decimal
from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from apps.inventory.services.stock_service import StockService
from apps.inventory.models.stock import Item, MovementType
from apps.recipes.models.recipe import Recipe
from apps.organization.models.tenant import Branch


class SalesOrderDepletionAPIView(APIView):
    """
    REST endpoint for Frontend POS systems to send sales order events.
    Automatically maps recipes to ingredient quantities and executes automated FIFO stock depletion.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data
        order_number = data.get("order_number", f"POS-{request.user.id}")
        branch_id = data.get("branch_id")
        items_data = data.get("items", [])

        if not items_data:
            return Response(
                {"status": "error", "message": "No sales items provided in order payload."},
                status=status.HTTP_400_BAD_REQUEST
            )

        tenant = getattr(request, "tenant", None) or request.user.tenant
        branch = None
        if branch_id:
            branch = Branch.objects.filter(tenant=tenant, id=branch_id).first()
        if not branch:
            branch = getattr(request, "branch", None) or request.user.home_branch

        if not branch:
            return Response(
                {"status": "error", "message": "Valid branch context is required for sales depletion."},
                status=status.HTTP_400_BAD_REQUEST
            )

        total_cogs_ngn = Decimal("0.00")
        depletion_summary = []

        for sale_item in items_data:
            recipe_id = sale_item.get("recipe_id")
            sold_qty = Decimal(str(sale_item.get("quantity", 1)))

            recipe = Recipe.objects.filter(tenant=tenant, id=recipe_id).first()
            if not recipe:
                continue

            recipe_multiplier = sold_qty / recipe.yield_quantity if recipe.yield_quantity > Decimal("0.000") else Decimal("1.00")

            for ing in recipe.ingredients.select_related("item").all():
                needed_ing_qty = ing.quantity * recipe_multiplier * (Decimal("1.00") + (ing.wastage_percentage / Decimal("100.00")))
                
                movements = StockService.deplete_stock_fifo(
                    tenant=tenant,
                    branch=branch,
                    item=ing.item,
                    quantity_to_deplete=needed_ing_qty,
                    movement_type=MovementType.SALE_DEPLETION,
                    reference_number=order_number,
                    performed_by=request.user,
                    notes=f"Automated POS sale depletion for order #{order_number} ({recipe.name} x {sold_qty})",
                )

                item_cogs = sum(abs(m.total_cost) for m in movements)
                total_cogs_ngn += item_cogs

                depletion_summary.append({
                    "item_sku": ing.item.sku,
                    "item_name": ing.item.name,
                    "quantity_depleted": float(needed_ing_qty),
                    "cogs_ngn": float(item_cogs),
                })

        return Response(
            {
                "status": "success",
                "message": f"Sales Order #{order_number} depleted successfully via FIFO engine.",
                "order_number": order_number,
                "total_cogs_ngn": float(total_cogs_ngn),
                "currency": "NGN",
                "depleted_items": depletion_summary,
            },
            status=status.HTTP_200_OK
        )


class KitchenWasteLogAPIView(APIView):
    """
    Streamlined REST API endpoint for kitchen staff/chefs to log spoiled, burned, or dropped food
    immediately into FIFO stock depletion.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        data = request.data
        item_id = data.get("item_id")
        qty = Decimal(str(data.get("quantity", 0)))
        reason = data.get("reason", "Kitchen spoilage / waste")

        if qty <= Decimal("0.000"):
            return Response(
                {"status": "error", "message": "Waste quantity must be greater than zero."},
                status=status.HTTP_400_BAD_REQUEST
            )

        tenant = getattr(request, "tenant", None) or request.user.tenant
        branch = getattr(request, "branch", None) or request.user.home_branch
        item = Item.objects.filter(tenant=tenant, id=item_id).first()

        if not item:
            return Response(
                {"status": "error", "message": "Item not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        movements = StockService.deplete_stock_fifo(
            tenant=tenant,
            branch=branch,
            item=item,
            quantity_to_deplete=qty,
            movement_type=MovementType.WASTE,
            reference_number=f"WASTE-{request.user.id}",
            performed_by=request.user,
            notes=f"Kitchen Spoilage Log: {reason}",
        )

        total_waste_cost = sum(abs(m.total_cost) for m in movements)

        return Response(
            {
                "status": "success",
                "message": f"Logged {qty} {item.uom.symbol} of {item.name} as kitchen waste.",
                "item_name": item.name,
                "waste_quantity": float(qty),
                "total_cost_ngn": float(total_waste_cost),
                "currency": "NGN",
            },
            status=status.HTTP_200_OK
        )
