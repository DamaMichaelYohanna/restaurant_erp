from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.organization.models.tenant import Tenant, Branch
from apps.authentication.models.user import User, UserRole
from apps.inventory.models.stock import (
    ItemCategory, UnitOfMeasure, Item, StockLevel, StockBatch, StockMovement, CostingMethod, MovementType
)
from apps.procurement.models.supplier import Supplier, PurchaseOrder, PurchaseOrderItem, POStatus
from apps.recipes.models.recipe import Recipe, RecipeIngredient
from apps.finance.models.ledger import Account, AccountType, JournalEntry, JournalLine, JournalEntryStatus


class Command(BaseCommand):
    help = "Seeds database with real multi-tenant demo data and 5 role test user accounts (password: 12345678)."

    def handle(self, *args, **options):
        self.stdout.write(self.style.WARNING("Seeding Restaurant ERP demo data..."))

        # 1. Tenant & Branches
        tenant, _ = Tenant.objects.get_or_create(
            slug="royal-feast",
            defaults={"name": "Royal Feast Restaurant Group", "is_active": True}
        )

        main_branch, _ = Branch.objects.get_or_create(
            tenant=tenant,
            code="CS-MAIN",
            defaults={
                "name": "Central Store & Kitchen",
                "is_main_branch": True,
                "address": "Victoria Island, Lagos",
                "phone": "+234 803 123 4567"
            }
        )

        lekki_branch, _ = Branch.objects.get_or_create(
            tenant=tenant,
            code="OUT-LEKKI",
            defaults={
                "name": "Lekki Outlet Kitchen",
                "is_main_branch": False,
                "address": "Lekki Phase 1, Lagos",
                "phone": "+234 802 111 2222"
            }
        )

        # 2. Test User Accounts (Password: 12345678)
        users_data = [
            {
                "email": "admin@royalfeast.ng",
                "first_name": "Admin",
                "last_name": "User",
                "role": UserRole.TENANT_ADMIN,
                "home_branch": main_branch,
                "is_staff": True,
                "is_superuser": True,
            },
            {
                "email": "storekeeper@royalfeast.ng",
                "first_name": "Tunde",
                "last_name": "Bakare",
                "role": UserRole.INVENTORY_MANAGER,
                "home_branch": main_branch,
                "is_staff": True,
                "is_superuser": False,
            },
            {
                "email": "chef@royalfeast.ng",
                "first_name": "Chef",
                "last_name": "Emeka",
                "role": UserRole.CHEF,
                "home_branch": main_branch,
                "is_staff": True,
                "is_superuser": False,
            },
            {
                "email": "accountant@royalfeast.ng",
                "first_name": "Bisi",
                "last_name": "Adeleke",
                "role": UserRole.ACCOUNTANT,
                "home_branch": main_branch,
                "is_staff": True,
                "is_superuser": False,
            },
            {
                "email": "manager@royalfeast.ng",
                "first_name": "Kemi",
                "last_name": "Ojo",
                "role": UserRole.BRANCH_MANAGER,
                "home_branch": lekki_branch,
                "is_staff": True,
                "is_superuser": False,
            },
        ]

        for udata in users_data:
            user = User.objects.filter(email=udata["email"]).first()
            if not user:
                user = User.objects.create_user(
                    email=udata["email"],
                    password="12345678",
                    first_name=udata["first_name"],
                    last_name=udata["last_name"],
                    role=udata["role"],
                    tenant=tenant,
                    home_branch=udata["home_branch"],
                    is_staff=udata["is_staff"],
                    is_superuser=udata["is_superuser"],
                )
                self.stdout.write(self.style.SUCCESS(f"  + Created User: {user.email} ({user.role})"))
            else:
                user.set_password("12345678")
                user.save()

        # 3. Units of Measure & Categories
        kg, _ = UnitOfMeasure.objects.get_or_create(tenant=tenant, symbol="kg", defaults={"name": "Kilogram"})
        liter, _ = UnitOfMeasure.objects.get_or_create(tenant=tenant, symbol="L", defaults={"name": "Liter"})
        pcs, _ = UnitOfMeasure.objects.get_or_create(tenant=tenant, symbol="pcs", defaults={"name": "Pieces"})

        meats_cat, _ = ItemCategory.objects.get_or_create(tenant=tenant, name="Raw Meats & Poultry")
        prep_cat, _ = ItemCategory.objects.get_or_create(tenant=tenant, name="Prep & Sauces")
        garnish_cat, _ = ItemCategory.objects.get_or_create(tenant=tenant, name="High-Volume Garnishes")

        # 4. Stock Items
        beef, _ = Item.objects.get_or_create(
            tenant=tenant, sku="BEEF-RIBEYE",
            defaults={
                "name": "Prime Ribeye Beef",
                "category": meats_cat,
                "uom": kg,
                "costing_method": CostingMethod.FIFO,
                "standard_cost": Decimal("4500.00"),
                "reorder_level": Decimal("25.000"),
            }
        )

        chicken, _ = Item.objects.get_or_create(
            tenant=tenant, sku="CHICKEN-WHOLE",
            defaults={
                "name": "Whole Farm Chicken",
                "category": meats_cat,
                "uom": kg,
                "costing_method": CostingMethod.FIFO,
                "standard_cost": Decimal("2200.00"),
                "reorder_level": Decimal("40.000"),
            }
        )

        sauce_item, _ = Item.objects.get_or_create(
            tenant=tenant, sku="SAUCE-TOMATO-BATCH",
            defaults={
                "name": "Batch Tomato & Pepper Base",
                "category": prep_cat,
                "uom": liter,
                "costing_method": CostingMethod.FIFO,
                "standard_cost": Decimal("1200.00"),
                "reorder_level": Decimal("15.000"),
            }
        )

        garlic_garnish, _ = Item.objects.get_or_create(
            tenant=tenant, sku="GARLIC-CHOPPED",
            defaults={
                "name": "Chopped Garlic Garnish (Prep)",
                "category": garnish_cat,
                "uom": kg,
                "costing_method": CostingMethod.STANDARD,
                "standard_cost": Decimal("650.00"),
                "reorder_level": Decimal("5.000"),
            }
        )

        # 5. Initial Stock Batches in Central Store
        if not StockBatch.objects.filter(tenant=tenant).exists():
            b1 = StockBatch.objects.create(
                tenant=tenant, branch=main_branch, item=beef,
                batch_number="LOT-20260701-A",
                unit_cost=Decimal("4200.00"),
                initial_quantity=Decimal("50.000"),
                remaining_quantity=Decimal("20.000"),
                is_active=True,
            )
            b2 = StockBatch.objects.create(
                tenant=tenant, branch=main_branch, item=beef,
                batch_number="LOT-20260715-B",
                unit_cost=Decimal("4600.00"),
                initial_quantity=Decimal("60.000"),
                remaining_quantity=Decimal("60.000"),
                is_active=True,
            )
            StockBatch.objects.create(
                tenant=tenant, branch=main_branch, item=chicken,
                batch_number="LOT-CHICK-01",
                unit_cost=Decimal("2200.00"),
                initial_quantity=Decimal("80.000"),
                remaining_quantity=Decimal("80.000"),
                is_active=True,
            )

            StockLevel.objects.get_or_create(tenant=tenant, branch=main_branch, item=beef, defaults={"quantity_on_hand": Decimal("80.000")})
            StockLevel.objects.get_or_create(tenant=tenant, branch=main_branch, item=chicken, defaults={"quantity_on_hand": Decimal("80.000")})
            StockLevel.objects.get_or_create(tenant=tenant, branch=main_branch, item=sauce_item, defaults={"quantity_on_hand": Decimal("30.000")})
            StockLevel.objects.get_or_create(tenant=tenant, branch=main_branch, item=garlic_garnish, defaults={"quantity_on_hand": Decimal("15.000")})

            StockMovement.objects.create(
                tenant=tenant, branch=main_branch, item=beef, batch=b1,
                movement_type=MovementType.RECEIPT, quantity=Decimal("50.000"),
                unit_cost=Decimal("4200.00"), total_cost=Decimal("210000.00"),
                reference_number="GRN-CS01-00001", notes="Initial Batch Lot Ingest"
            )

        # 6. Supplier & Purchase Order
        supplier, _ = Supplier.objects.get_or_create(
            tenant=tenant, code="SUP-VALLEY",
            defaults={"name": "Valley Fresh Foods Ltd", "email": "orders@valleyfresh.ng", "phone": "+234 802 999 0000"}
        )

        if not PurchaseOrder.objects.filter(tenant=tenant).exists():
            po = PurchaseOrder.objects.create(
                tenant=tenant, branch=main_branch, supplier=supplier,
                po_number="PO-CS01-00102", order_date=timezone.now().date(),
                status=POStatus.APPROVED, total_amount=Decimal("225000.00")
            )
            PurchaseOrderItem.objects.create(
                tenant=tenant, po=po, item=beef,
                quantity_ordered=Decimal("50.000"), unit_cost=Decimal("4500.00"), subtotal=Decimal("225000.00")
            )

        # 7. Signature Recipe
        recipe, _ = Recipe.objects.get_or_create(
            tenant=tenant, name="Royal Jollof Sauce Prep",
            defaults={
                "yield_quantity": Decimal("20.000"),
                "yield_uom": liter,
                "preparation_time_mins": 45,
                "instructions": "Simmer fresh tomatoes, red peppers, and garlic in central store kettle."
            }
        )
        if not recipe.ingredients.exists():
            RecipeIngredient.objects.create(
                tenant=tenant, recipe=recipe, item=beef,
                quantity=Decimal("5.000"), uom=kg, wastage_percentage=Decimal("0.00")
            )
            RecipeIngredient.objects.create(
                tenant=tenant, recipe=recipe, item=garlic_garnish,
                quantity=Decimal("1.500"), uom=kg, wastage_percentage=Decimal("0.00")
            )

        # 8. Chart of Accounts
        Account.objects.get_or_create(tenant=tenant, code="1010", defaults={"name": "Raw Material Inventory", "account_type": AccountType.ASSET})
        Account.objects.get_or_create(tenant=tenant, code="2010", defaults={"name": "Accounts Payable - Suppliers", "account_type": AccountType.LIABILITY})
        Account.objects.get_or_create(tenant=tenant, code="5050", defaults={"name": "Inventory Shrinkage & Transit Loss", "account_type": AccountType.EXPENSE})

        self.stdout.write(self.style.SUCCESS("Successfully seeded ERP demo data with 5 role test accounts (password: 12345678)."))
