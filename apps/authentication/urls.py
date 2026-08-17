from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from apps.authentication.api.views import RegisterTenantView, MeView

app_name = "authentication"

urlpatterns = [
    path("register-tenant/", RegisterTenantView.as_view(), name="register-tenant"),
    path("token/", TokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("me/", MeView.as_view(), name="me"),
]
