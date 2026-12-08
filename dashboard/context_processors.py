"""Template context shared by every page."""

from .models import PharmacySettings
from .permissions import (
    user_has_role, ROLE_MANAGER, ROLE_PHARMACIST, ROLE_CASHIER,
)


def pharmacy_context(request):
    try:
        pharmacy = PharmacySettings.get_solo()
    except Exception:
        pharmacy = None

    user = getattr(request, 'user', None)
    authenticated = bool(user and user.is_authenticated)

    return {
        'pharmacy': pharmacy,
        'nav_is_manager': authenticated and user_has_role(user, ROLE_MANAGER),
        'nav_is_pharmacist': authenticated and user_has_role(user, ROLE_PHARMACIST),
        'nav_is_cashier': authenticated and user_has_role(user, ROLE_CASHIER),
    }
