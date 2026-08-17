from rest_framework import serializers
from apps.authentication.models.user import User
from apps.organization.models.tenant import Tenant, Branch


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ["public_id", "name", "slug", "domain", "is_active", "created_at"]


class BranchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Branch
        fields = ["public_id", "name", "code", "address", "phone", "is_main_branch", "is_active"]


class UserSerializer(serializers.ModelSerializer):
    tenant = TenantSerializer(read_only=True)
    home_branch = BranchSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["public_id", "email", "first_name", "last_name", "phone", "role", "tenant", "home_branch", "is_active"]


class TenantRegistrationSerializer(serializers.Serializer):
    company_name = serializers.CharField(max_length=255)
    admin_email = serializers.EmailField()
    admin_password = serializers.CharField(min_length=8, write_only=True)
    admin_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
