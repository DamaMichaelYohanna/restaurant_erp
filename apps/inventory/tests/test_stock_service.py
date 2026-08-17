from decimal import Decimal
from django.test import TestCase
from apps.organization.models.tenant import Tenant, Branch
from apps.inventory.models.stock import (
    ItemCategory,
    UnitOfMeasure,
    Item,
    StockLevel,
    StockBatch,
    StockMovement,
    CostingMethod,
    MovementType,
)
from apps.inventory.services.stock_service import StockService


class StockServiceTestCase(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Test Restaurant", slug="test-rest")
        self.branch = Branch.objects.create(
            tenant=self.tenant, name="Main Kitchen", code="MK-01", is_main_branch=True
        )
        self.category = ItemCategory.objects.create(tenant=self.tenant, name="Raw Ingredients")
        self.uom_kg = UnitOfMeasure.objects.create(tenant=self.tenant, name="Kilogram", symbol="kg")

        # FIFO Item (e.g., Fresh Beef)
        self.fifo_item = Item.objects.create(
            tenant=self.tenant,
            sku="BEEF-001",
            name="Fresh Beef",
            category=self.category,
            uom=self.uom_kg,
            costing_method=CostingMethod.FIFO,
            standard_cost=Decimal("4000.00"),
        )

        # Standard Cost Item (e.g., Chopped Garlic Garnish)
        self.standard_item = Item.objects.create(
            tenant=self.tenant,
            sku="GARLIC-001",
            name="Chopped Garlic",
            category=self.category,
            uom=self.uom_kg,
            costing_method=CostingMethod.STANDARD,
            standard_cost=Decimal("500.00"),
        )

    def test_create_stock_batch(self):
        batch = StockService.create_stock_batch(
            tenant=self.tenant,
            branch=self.branch,
            item=self.fifo_item,
            batch_number="BATCH-001",
            unit_cost=Decimal("3500.00"),
            quantity=Decimal("50.000"),
        )

        self.assertEqual(batch.batch_number, "BATCH-001")
        self.assertEqual(batch.remaining_quantity, Decimal("50.000"))
        
        stock_level = StockLevel.objects.get(tenant=self.tenant, branch=self.branch, item=self.fifo_item)
        self.assertEqual(stock_level.quantity_on_hand, Decimal("50.000"))

        mvt = StockMovement.objects.get(tenant=self.tenant, branch=self.branch, item=self.fifo_item)
        self.assertEqual(mvt.movement_type, MovementType.RECEIPT)
        self.assertEqual(mvt.quantity, Decimal("50.000"))
        self.assertEqual(mvt.total_cost, Decimal("175000.00"))

    def test_deplete_stock_fifo_oldest_first(self):
        # Create Batch 1 (Oldest, cost 3000)
        b1 = StockService.create_stock_batch(
            tenant=self.tenant,
            branch=self.branch,
            item=self.fifo_item,
            batch_number="BATCH-OLD",
            unit_cost=Decimal("3000.00"),
            quantity=Decimal("10.000"),
        )
        # Create Batch 2 (Newer, cost 4000)
        b2 = StockService.create_stock_batch(
            tenant=self.tenant,
            branch=self.branch,
            item=self.fifo_item,
            batch_number="BATCH-NEW",
            unit_cost=Decimal("4000.00"),
            quantity=Decimal("20.000"),
        )

        # Deplete 15 kg (should consume ALL 10 kg of B1, and 5 kg of B2)
        movements = StockService.deplete_stock_fifo(
            tenant=self.tenant,
            branch=self.branch,
            item=self.fifo_item,
            quantity_to_deplete=Decimal("15.000"),
            movement_type=MovementType.SALE_DEPLETION,
            reference_number="SALE-001",
        )

        self.assertEqual(len(movements), 2)
        
        # Check B1 depleted fully
        b1.refresh_from_db()
        self.assertEqual(b1.remaining_quantity, Decimal("0.000"))
        self.assertFalse(b1.is_active)

        # Check B2 partially depleted
        b2.refresh_from_db()
        self.assertEqual(b2.remaining_quantity, Decimal("15.000"))
        self.assertTrue(b2.is_active)

        # Check aggregate stock level
        stock_level = StockLevel.objects.get(tenant=self.tenant, branch=self.branch, item=self.fifo_item)
        self.assertEqual(stock_level.quantity_on_hand, Decimal("15.000"))

    def test_deplete_stock_standard_costing_fallback(self):
        # Initial stock setup for standard costing item
        stock_level, _ = StockLevel.objects.get_or_create(
            tenant=self.tenant,
            branch=self.branch,
            item=self.standard_item,
            defaults={"quantity_on_hand": Decimal("100.000")}
        )

        movements = StockService.deplete_stock_fifo(
            tenant=self.tenant,
            branch=self.branch,
            item=self.standard_item,
            quantity_to_deplete=Decimal("10.000"),
            movement_type=MovementType.PRODUCTION_CONSUMPTION,
            reference_number="PROD-GARLIC-01",
        )

        self.assertEqual(len(movements), 1)
        mvt = movements[0]
        self.assertIsNone(mvt.batch)
        self.assertEqual(mvt.unit_cost, Decimal("500.00"))
        self.assertEqual(mvt.total_cost, Decimal("-5000.00"))

        stock_level.refresh_from_db()
        self.assertEqual(stock_level.quantity_on_hand, Decimal("90.000"))

    def test_insufficient_stock_raises_exception(self):
        with self.assertRaises(ValueError):
            StockService.deplete_stock_fifo(
                tenant=self.tenant,
                branch=self.branch,
                item=self.fifo_item,
                quantity_to_deplete=Decimal("100.000"),
                movement_type=MovementType.SALE_DEPLETION,
                reference_number="SALE-FAIL",
            )
