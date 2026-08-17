from rest_framework import viewsets, permissions
from apps.inventory.models.stock import (
    ItemCategory,
    UnitOfMeasure,
    Item,
    StockLevel,
    StockBatch,
    StockMovement,
)
from apps.inventory.api.serializers import (
    ItemCategorySerializer,
    UnitOfMeasureSerializer,
    ItemSerializer,
    StockLevelSerializer,
    StockBatchSerializer,
    StockMovementSerializer,
)


class TenantScopedViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        if hasattr(self.request, "tenant") and self.request.tenant:
            qs = qs.filter(tenant=self.request.tenant)
        return qs

    def perform_create(self, serializer):
        serializer.save(tenant=self.request.tenant)


class ItemCategoryViewSet(TenantScopedViewSet):
    queryset = ItemCategory.objects.all()
    serializer_class = ItemCategorySerializer


class UnitOfMeasureViewSet(TenantScopedViewSet):
    queryset = UnitOfMeasure.objects.all()
    serializer_class = UnitOfMeasureSerializer


class ItemViewSet(TenantScopedViewSet):
    queryset = Item.objects.select_related("category", "uom").all()
    serializer_class = ItemSerializer
    filterset_fields = ["category", "costing_method", "is_active"]
    search_fields = ["name", "sku"]


class StockLevelViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    queryset = StockLevel.objects.select_related("item", "item__uom", "branch").all()
    serializer_class = StockLevelSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if hasattr(self.request, "tenant") and self.request.tenant:
            qs = qs.filter(tenant=self.request.tenant)
        if hasattr(self.request, "branch") and self.request.branch:
            qs = qs.filter(branch=self.request.branch)
        return qs


class StockBatchViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    queryset = StockBatch.objects.select_related("item", "branch").all()
    serializer_class = StockBatchSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if hasattr(self.request, "tenant") and self.request.tenant:
            qs = qs.filter(tenant=self.request.tenant)
        if hasattr(self.request, "branch") and self.request.branch:
            qs = qs.filter(branch=self.request.branch)
        return qs


class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [permissions.IsAuthenticated]
    queryset = StockMovement.objects.select_related("item", "branch", "batch").all()
    serializer_class = StockMovementSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        if hasattr(self.request, "tenant") and self.request.tenant:
            qs = qs.filter(tenant=self.request.tenant)
        if hasattr(self.request, "branch") and self.request.branch:
            qs = qs.filter(branch=self.request.branch)
        return qs
