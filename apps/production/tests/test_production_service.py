from decimal import Decimal
from django.test import TestCase
from apps.organization.models.tenant import Tenant, Branch
from apps.inventory.models.stock import ItemCategory, UnitOfMeasure, Item, StockBatch, StockLevel, CostingMethod
from apps.inventory.services.stock_service import StockService
from apps.recipes.models.recipe import Recipe, RecipeIngredient
from apps.production.models.batch import BatchStatus
from apps.production.services.production_service import ProductionService


class ProductionServiceTestCase(TestCase):
    def setUp(self):
        self.tenant = Tenant.objects.create(name="Kitchen Production Corp", slug="kitchen-corp")
        self.branch = Branch.objects.create(
            tenant=self.tenant, name="Main Kitchen", code="MK-01", is_main_branch=True
        )
        self.category = ItemCategory.objects.create(tenant=self.tenant, name="Prep & Sauces")
        self.uom_l = UnitOfMeasure.objects.create(tenant=self.tenant, name="Liter", symbol="L")
        self.uom_kg = UnitOfMeasure.objects.create(tenant=self.tenant, name="Kilogram", symbol="kg")

        # Raw materials
        self.tomatoes = Item.objects.create(
            tenant=self.tenant,
            sku="TOM-001",
            name="Fresh Tomatoes",
            category=self.category,
            uom=self.uom_kg,
            costing_method=CostingMethod.FIFO,
        )

        # Ingest raw tomatoes stock batch (100 kg @ ₦500/kg)
        StockService.create_stock_batch(
            tenant=self.tenant,
            branch=self.branch,
            item=self.tomatoes,
            batch_number="RAW-TOM-01",
            unit_cost=Decimal("500.00"),
            quantity=Decimal("100.000"),
        )

        # Finished prep item (Batch Tomato Sauce)
        self.tomato_sauce = Item.objects.create(
            tenant=self.tenant,
            sku="SAUCE-TOM-01",
            name="Batch Tomato Sauce",
            category=self.category,
            uom=self.uom_l,
            costing_method=CostingMethod.FIFO,
        )

        # Recipe definition: 10 L sauce yield requires 20 kg tomatoes
        self.recipe = Recipe.objects.create(
            tenant=self.tenant,
            name="Signature Tomato Sauce",
            yield_quantity=Decimal("10.000"),
            yield_uom=self.uom_l,
        )
        RecipeIngredient.objects.create(
            tenant=self.tenant,
            recipe=self.recipe,
            item=self.tomatoes,
            quantity=Decimal("20.000"),
            uom=self.uom_kg,
            wastage_percentage=Decimal("0.00"),
        )

    def test_production_batch_execution(self):
        # 1. Start production batch
        batch = ProductionService.start_production_batch(
            tenant=self.tenant,
            branch=self.branch,
            recipe=self.recipe,
            yield_item=self.tomato_sauce,
            planned_quantity=Decimal("10.000"),
        )
        self.assertEqual(batch.status, BatchStatus.IN_PROGRESS)

        # 2. Complete production batch (actual yield 10 L)
        completed_batch = ProductionService.complete_production_batch(
            batch=batch,
            actual_quantity=Decimal("10.000"),
        )

        self.assertEqual(completed_batch.status, BatchStatus.COMPLETED)
        self.assertEqual(completed_batch.total_cost, Decimal("10000.00"))  # 20 kg * ₦500 = ₦10,000

        # Check raw tomatoes depleted from 100 kg to 80 kg
        tomato_stock = StockLevel.objects.get(tenant=self.tenant, branch=self.branch, item=self.tomatoes)
        self.assertEqual(tomato_stock.quantity_on_hand, Decimal("80.000"))

        # Check fresh yield batch created for tomato sauce (10 L @ ₦1,000/L)
        sauce_stock = StockLevel.objects.get(tenant=self.tenant, branch=self.branch, item=self.tomato_sauce)
        self.assertEqual(sauce_stock.quantity_on_hand, Decimal("10.000"))

        yield_batch = StockBatch.objects.get(tenant=self.tenant, branch=self.branch, item=self.tomato_sauce)
        self.assertEqual(yield_batch.remaining_quantity, Decimal("10.000"))
        self.assertEqual(yield_batch.unit_cost, Decimal("1000.00"))
