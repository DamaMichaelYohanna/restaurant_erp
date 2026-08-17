from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from apps.production.models.batch import ProductionBatch, BatchStatus
from apps.inventory.services.stock_service import StockService
from apps.inventory.models.stock import MovementType


class ProductionService:
    """
    Service layer governing kitchen production workflows, raw ingredient depletion,
    and prep item yield batch creation.
    """

    @staticmethod
    @transaction.atomic
    def start_production_batch(tenant, branch, recipe, yield_item, planned_quantity: Decimal, produced_by=None, notes: str = "") -> ProductionBatch:
        """
        Schedules/starts a new kitchen production batch.
        """
        batch_count = ProductionBatch.objects.filter(tenant=tenant).count() + 1
        batch_number = f"PROD-{branch.code}-{batch_count:05d}"

        batch = ProductionBatch.objects.create(
            tenant=tenant,
            branch=branch,
            recipe=recipe,
            yield_item=yield_item,
            batch_number=batch_number,
            planned_quantity=planned_quantity,
            status=BatchStatus.IN_PROGRESS,
            produced_by=produced_by,
            started_at=timezone.now(),
            notes=notes,
        )
        return batch

    @staticmethod
    @transaction.atomic
    def complete_production_batch(
        batch: ProductionBatch,
        actual_quantity: Decimal,
        expiry_date=None,
        performed_by=None
    ) -> ProductionBatch:
        """
        Completes a kitchen production batch:
        1. Automatically depletes raw ingredient stock from inventory via FIFO batch depletion.
        2. Ingests the resulting prep product into inventory as a new StockBatch lot.
        """
        if batch.status != BatchStatus.IN_PROGRESS:
            raise ValueError(f"Batch #{batch.batch_number} is not IN_PROGRESS.")

        recipe = batch.recipe
        multiplier = actual_quantity / recipe.yield_quantity if recipe.yield_quantity > Decimal("0.000") else Decimal("1.00")

        total_production_cost = Decimal("0.00")

        # 1. Deplete raw ingredients using FIFO
        for ing in recipe.ingredients.select_related("item").all():
            effective_ing_qty = ing.quantity * multiplier * (Decimal("1.00") + (ing.wastage_percentage / Decimal("100.00")))
            
            movements = StockService.deplete_stock_fifo(
                tenant=batch.tenant,
                branch=batch.branch,
                item=ing.item,
                quantity_to_deplete=effective_ing_qty,
                movement_type=MovementType.PRODUCTION_CONSUMPTION,
                reference_number=batch.batch_number,
                performed_by=performed_by,
                notes=f"Kitchen consumption for Production Batch #{batch.batch_number}",
            )
            for mvt in movements:
                total_production_cost += abs(mvt.total_cost)

        unit_yield_cost = (
            total_production_cost / actual_quantity
            if actual_quantity > Decimal("0.000")
            else Decimal("0.00")
        )

        # 2. Ingest produced prep yield item into inventory as a new StockBatch lot
        StockService.create_stock_batch(
            tenant=batch.tenant,
            branch=batch.branch,
            item=batch.yield_item,
            batch_number=f"YIELD-{batch.batch_number}",
            unit_cost=unit_yield_cost,
            quantity=actual_quantity,
            expiry_date=expiry_date,
            performed_by=performed_by,
            reference_number=batch.batch_number,
            movement_type=MovementType.PRODUCTION_YIELD,
            notes=f"Yield from Kitchen Batch #{batch.batch_number}",
        )

        batch.actual_quantity = actual_quantity
        batch.total_cost = total_production_cost
        batch.status = BatchStatus.COMPLETED
        batch.completed_at = timezone.now()
        batch.save(update_fields=["actual_quantity", "total_cost", "status", "completed_at", "updated_at"])

        return batch
