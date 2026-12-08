"""Small helper for writing audit-trail entries from any app."""

from .models import AuditLog


def client_ip(request):
    if request is None:
        return None
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def log_action(request, action, obj=None, model_name='', object_id='',
               object_repr='', details=''):
    """Record a sensitive action. Never raises if logging fails."""
    try:
        user = getattr(request, 'user', None)
        if user is not None and not user.is_authenticated:
            user = None
        if obj is not None:
            model_name = model_name or obj.__class__.__name__
            object_id = object_id or str(getattr(obj, 'pk', ''))
            object_repr = object_repr or str(obj)
        return AuditLog.objects.create(
            user=user,
            action=action,
            model_name=model_name[:100],
            object_id=str(object_id)[:50],
            object_repr=str(object_repr)[:255],
            details=details,
            ip_address=client_ip(request),
        )
    except Exception:
        # Auditing must never break the primary operation.
        return None
