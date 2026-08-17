from django.db import transaction
from django.utils.text import slugify
from apps.organization.models.tenant import Tenant, Branch
from apps.authentication.models.user import User, UserRole


class AuthService:
    """
    Domain service for tenant onboarding, user registration, and identity management.
    """

    @staticmethod
    @transaction.atomic
    def register_tenant(company_name: str, admin_email: str, password: str, admin_name: str = "") -> tuple[Tenant, User]:
        """
        Onboards a new Tenant company, creates a default Main Branch (Central Store),
        and provisions the Tenant Administrator account.
        """
        base_slug = slugify(company_name)
        slug = base_slug
        counter = 1
        while Tenant.objects.filter(slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1

        tenant = Tenant.objects.create(
            name=company_name,
            slug=slug,
            is_active=True,
        )

        main_branch = Branch.objects.create(
            tenant=tenant,
            name="Central Store & Main Kitchen",
            code="MAIN-01",
            is_main_branch=True,
            is_active=True,
        )

        name_parts = admin_name.split(" ", 1) if admin_name else ["", ""]
        first_name = name_parts[0]
        last_name = name_parts[1] if len(name_parts) > 1 else ""

        admin_user = User.objects.create_user(
            email=admin_email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            role=UserRole.TENANT_ADMIN,
            tenant=tenant,
            home_branch=main_branch,
            is_staff=True,
            is_active=True,
        )

        return tenant, admin_user
