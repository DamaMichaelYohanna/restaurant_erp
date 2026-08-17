from django.utils.deprecation import MiddlewareMixin
from apps.organization.models.tenant import Tenant, Branch


class TenantMiddleware(MiddlewareMixin):
    """
    Middleware to resolve and attach tenant and active branch context to every HTTP request.
    """
    def process_request(self, request):
        request.tenant = None
        request.branch = None

        if hasattr(request, "user") and request.user.is_authenticated:
            if hasattr(request.user, "tenant") and request.user.tenant:
                request.tenant = request.user.tenant

            if hasattr(request.user, "home_branch") and request.user.home_branch:
                request.branch = request.user.home_branch

        # Header override for multi-branch switching within authorized tenant
        tenant_hdr = request.headers.get("X-Tenant-ID")
        branch_hdr = request.headers.get("X-Branch-ID")

        if tenant_hdr and not request.tenant:
            try:
                request.tenant = Tenant.objects.get(public_id=tenant_hdr, is_active=True)
            except (Tenant.DoesNotExist, ValueError):
                pass

        if branch_hdr and request.tenant:
            try:
                request.branch = Branch.objects.get(
                    public_id=branch_hdr,
                    tenant=request.tenant,
                    is_active=True
                )
            except (Branch.DoesNotExist, ValueError):
                pass
