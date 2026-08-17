from rest_framework import serializers
from apps.inventory.models.stock import (
    ItemCategory,
    UnitOfMeasure,
    Item,
    StockLevel,
    StockBatch,
    StockMovement,
)


class ItemCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemCategory
        fields = ["public_id", "name", "description"]


class UnitOfMeasureSerializer(serializers.ModelSerializer):
    class Meta:
        model = UnitOfMeasure
        fields = ["public_id", "name", "symbol"]


class ItemSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    uom_symbol = serializers.CharField(source="uom.symbol", read_only=True)

    class Meta:
        model = Item
        fields = [
            "public_id",
            "sku",
            "name",
            "category",
            "category_name",
            "uom",
            "uom_symbol",
            "costing_method",
            "standard_cost",
            "reorder_level",
            "is_active",
        ]


class StockLevelSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    uom_symbol = serializers.CharField(source="item.uom.symbol", read_only=True)

    class Meta:
        model = StockLevel
        fields = [
            "public_id",
            "item_name",
            "branch_name",
            "quantity_on_hand",
            "reserved_quantity",
            "available_quantity",
            "uom_symbol",
        ]


class StockBatchSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True)

    class Meta:
        model = StockBatch
        fields = [
            "public_id",
            "batch_number",
            "item_name",
            "branch_name",
            "unit_cost",
            "initial_quantity",
            "remaining_quantity",
            "expiry_date",
            "is_active",
            "created_at",
        ]


class StockMovementSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True, default=None)

    class Meta:
        model = StockMovement
        fields = [
            "public_id",
            "item_name",
            "branch_name",
            "batch_number",
            "movement_type",
            "quantity",
            "unit_cost",
            "total_cost",
            "reference_number",
            "created_at",
            "notes",
        ]
