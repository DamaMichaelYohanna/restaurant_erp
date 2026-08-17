from rest_framework import status, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from apps.authentication.services.auth_service import AuthService
from apps.authentication.api.serializers import (
    TenantRegistrationSerializer,
    UserSerializer,
)


class RegisterTenantView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = TenantRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        tenant, admin_user = AuthService.register_tenant(
            company_name=serializer.validated_data["company_name"],
            admin_email=serializer.validated_data["admin_email"],
            password=serializer.validated_data["admin_password"],
            admin_name=serializer.validated_data.get("admin_name", ""),
        )

        refresh = RefreshToken.for_user(admin_user)
        refresh["tenant_id"] = str(tenant.public_id)
        if admin_user.home_branch:
            refresh["branch_id"] = str(admin_user.home_branch.public_id)
        refresh["role"] = admin_user.role

        return Response(
            {
                "status": "success",
                "message": "Tenant registered successfully.",
                "user": UserSerializer(admin_user).data,
                "tokens": {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                },
            },
            status=status.HTTP_201_CREATED,
        )


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response({"status": "success", "user": serializer.data})
