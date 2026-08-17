from django.urls import path
from apps.dashboard.views import (
    DashboardView,
    SwitchRoleView,
    POSDepleteView,
    ReceiveGRNView,
    LogWasteView,
    CreateTransferView,
)

app_name = "dashboard"

urlpatterns = [
    path("", DashboardView.as_view(), name="index"),
    path("switch-role/", SwitchRoleView.as_view(), name="switch-role"),
    path("pos-deplete/", POSDepleteView.as_view(), name="pos-deplete"),
    path("receive-grn/", ReceiveGRNView.as_view(), name="receive-grn"),
    path("log-waste/", LogWasteView.as_view(), name="log-waste"),
    path("create-transfer/", CreateTransferView.as_view(), name="create-transfer"),
]
