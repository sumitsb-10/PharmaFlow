from django import template
from dashboard.permissions import user_has_role, ROLE_MANAGER, ROLE_PHARMACIST, ROLE_CASHIER

register = template.Library()


@register.filter(name='has_role')
def has_role(user, role_names):
    """Check if the user has any of the comma-separated roles.
    Usage: {% if user|has_role:'Manager,Pharmacist' %}
    """
    roles = [r.strip() for r in role_names.split(',') if r.strip()]
    return user_has_role(user, *roles)
