from decimal import Decimal
from django.db import transaction
from apps.inventory.models.stock import (
    Item,
    StockLevel,
    StockBatch,
    StockMovement,
    CostingMethod,
    MovementType,
)


class StockService:
    """
    Domain service governing inventory movements, automated FIFO batch ingestion & depletion,
    and standard costing fallback.
    """

    @staticmethod
    @transaction.atomic
    def create_stock_batch(
        tenant,
        branch,
        item: Item,
        batch_number: str,
        unit_cost: Decimal,
        quantity: Decimal,
        expiry_date=None,
        manufactured_date=None,
        grn_item=None,
        performed_by=None,
        reference_number: str = "",
        movement_type: str = MovementType.RECEIPT,
        notes: str = "",
    ) -> StockBatch:
        """
        Creates a new batch lot upon receiving goods (PO GRN or Production Yield),
        records a StockMovement, and increases StockLevel on hand.
        """
        stock_level, _ = StockLevel.objects.select_for_update().get_or_create(
            tenant=tenant,
            branch=branch,
            item=item,
            defaults={"quantity_on_hand": Decimal("0.000"), "reserved_quantity": Decimal("0.000")}
        )

        batch = StockBatch.objects.create(
            tenant=tenant,
            branch=branch,
            item=item,
            batch_number=batch_number,
            unit_cost=unit_cost,
            initial_quantity=quantity,
            remaining_quantity=quantity,
            expiry_date=expiry_date,
            manufactured_date=manufactured_date,
            grn_item=grn_item,
            is_active=True,
        )

        total_cost = quantity * unit_cost

        StockMovement.objects.create(
            tenant=tenant,
            branch=branch,
            item=item,
            batch=batch,
            movement_type=movement_type,
            quantity=quantity,
            unit_cost=unit_cost,
            total_cost=total_cost,
            reference_number=reference_number or f"BATCH-{batch_number}",
            performed_by=performed_by,
            notes=notes or f"Ingested Batch #{batch_number}",
        )

        stock_level.quantity_on_hand += quantity
        stock_level.save(update_fields=["quantity_on_hand", "updated_at"])

        return batch

    @staticmethod
    @transaction.atomic
    def deplete_stock_fifo(
        tenant,
        branch,
        item: Item,
        quantity_to_deplete: Decimal,
        movement_type: str,
        reference_number: str,
        performed_by=None,
        notes: str = "",
    ) -> list[StockMovement]:
        """
        Automated ingredient/stock depletion engine.
        - If item.costing_method == FIFO: Automatically consumes from oldest active StockBatch lots.
        - If item.costing_method == STANDARD: Deducts from aggregate stock using item standard cost.
        """
        if quantity_to_deplete <= Decimal("0.000"):
            raise ValueError("Depletion quantity must be greater than zero.")

        stock_level, _ = StockLevel.objects.select_for_update().get_or_create(
            tenant=tenant,
            branch=branch,
            item=item,
            defaults={"quantity_on_hand": Decimal("0.000"), "reserved_quantity": Decimal("0.000")}
        )

        if stock_level.quantity_on_hand < quantity_to_deplete:
            raise ValueError(
                f"Insufficient stock for item '{item.name}'. Available: {stock_level.quantity_on_hand}, Requested: {quantity_to_deplete}"
            )

        movements = []

        if item.costing_method == CostingMethod.STANDARD:
            unit_cost = item.standard_cost
            total_cost = quantity_to_deplete * unit_cost

            mvt = StockMovement.objects.create(
                tenant=tenant,
                branch=branch,
                item=item,
                batch=None,
                movement_type=movement_type,
                quantity=-quantity_to_deplete,
                unit_cost=unit_cost,
                total_cost=-total_cost,
                reference_number=reference_number,
                performed_by=performed_by,
                notes=notes or "Standard Costing automated depletion",
            )
            movements.append(mvt)
        else:
            # FIFO Automated Batch Depletion
            active_batches = StockBatch.objects.select_for_update().filter(
                tenant=tenant,
                branch=branch,
                item=item,
                is_active=True,
                remaining_quantity__gt=Decimal("0.000")
            ).order_by("created_at")

            remaining_to_deduct = quantity_to_deplete

            for batch in active_batches:
                if remaining_to_deduct <= Decimal("0.000"):
                    break

                deduct_from_batch = min(batch.remaining_quantity, remaining_to_deduct)
                batch.remaining_quantity -= deduct_from_batch
                if batch.remaining_quantity == Decimal("0.000"):
                    batch.is_active = False
                batch.save(update_fields=["remaining_quantity", "is_active", "updated_at"])

                total_batch_cost = deduct_from_batch * batch.unit_cost

                mvt = StockMovement.objects.create(
                    tenant=tenant,
                    branch=branch,
                    item=item,
                    batch=batch,
                    movement_type=movement_type,
                    quantity=-deduct_from_batch,
                    unit_cost=batch.unit_cost,
                    total_cost=-total_batch_cost,
                    reference_number=reference_number,
                    performed_by=performed_by,
                    notes=notes or f"Automated FIFO depletion from Batch #{batch.batch_number}",
                )
                movements.append(mvt)

                remaining_to_deduct -= deduct_from_batch

            if remaining_to_deduct > Decimal("0.000"):
                raise ValueError(
                    f"Batch tracking mismatch for item '{item.name}'. Unallocated batch quantity: {remaining_to_deduct}"
                )

        stock_level.quantity_on_hand -= quantity_to_deplete
        stock_level.save(update_fields=["quantity_on_hand", "updated_at"])

        return movements
