"""Role-Based Access Control (RBAC) helpers and decorators for PharmaFlow."""

from functools import wraps
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.shortcuts import redirect

ROLE_MANAGER = 'Manager'
ROLE_PHARMACIST = 'Pharmacist'
ROLE_CASHIER = 'Cashier'

ALL_ROLES = [ROLE_MANAGER, ROLE_PHARMACIST, ROLE_CASHIER]


def user_has_role(user, *role_names):
    """Check if the user is a superuser, staff, or belongs to any of the specified roles."""
    if not user.is_authenticated:
        return False
    if user.is_superuser or user.is_staff:
        return True
    return user.groups.filter(name__in=role_names).exists()


def role_required(*allowed_roles):
    """Decorator for views to enforce role-based access.

    If user is authenticated and possesses one of the allowed_roles, execution continues.
    Otherwise, raises PermissionDenied (HTTP 403) or redirects with a helpful error.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')

            if user_has_role(request.user, *allowed_roles):
                return view_func(request, *args, **kwargs)

            # User is authenticated but lacks required role
            if hasattr(request, '_messages') and request._messages is not None:
                try:
                    messages.error(
                        request,
                        f"Access denied. This action requires one of the following roles: {', '.join(allowed_roles)}."
                    )
                except Exception:
                    pass
            raise PermissionDenied(f"Required role: {', '.join(allowed_roles)}")
        return _wrapped_view
    return decorator


# Convenient shortcut decorators
manager_required = role_required(ROLE_MANAGER)
pharmacist_or_manager_required = role_required(ROLE_MANAGER, ROLE_PHARMACIST)
any_role_required = role_required(ROLE_MANAGER, ROLE_PHARMACIST, ROLE_CASHIER)
