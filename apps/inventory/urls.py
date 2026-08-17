from django.urls import path
from rest_framework.routers import DefaultRouter
from apps.inventory.api.views import (
    ItemCategoryViewSet,
    UnitOfMeasureViewSet,
    ItemViewSet,
    StockLevelViewSet,
    StockBatchViewSet,
    StockMovementViewSet,
)
from apps.inventory.api.sales_views import (
    SalesOrderDepletionAPIView,
    KitchenWasteLogAPIView,
)

app_name = "inventory"

router = DefaultRouter()
router.register("categories", ItemCategoryViewSet, basename="category")
router.register("uoms", UnitOfMeasureViewSet, basename="uom")
router.register("items", ItemViewSet, basename="item")
router.register("stock-levels", StockLevelViewSet, basename="stock-level")
router.register("batches", StockBatchViewSet, basename="batch")
router.register("movements", StockMovementViewSet, basename="movement")

urlpatterns = [
    path("sales/order/", SalesOrderDepletionAPIView.as_view(), name="sales-depletion"),
    path("waste-log/", KitchenWasteLogAPIView.as_view(), name="kitchen-waste-log"),
] + router.urls
