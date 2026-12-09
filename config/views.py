import logging
import os
import uuid

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import JsonResponse
from django.shortcuts import render

logger = logging.getLogger(__name__)


def health(request):
    """Lightweight liveness probe for Render / uptime monitors."""
    return JsonResponse({'status': 'ok'})


def _can_diagnose(user):
    return user.is_staff or user.groups.filter(name='Manager').exists()


def _boto_error_details(exc):
    """Extract the S3 error code/message from a botocore exception, if any."""
    response = getattr(exc, 'response', None)
    if isinstance(response, dict):
        error = response.get('Error', {})
        return error.get('Code'), error.get('Message')
    return None, None


@login_required
def storage_health(request):
    """Round-trip a tiny object through the active storage backend.

    Restricted to staff and the Manager group. Returns configuration shape and
    any provider error so a storage misconfiguration can be diagnosed from the
    browser without exposing credentials.
    """
    if not _can_diagnose(request.user):
        return JsonResponse({'detail': 'Not permitted.'}, status=403)

    backend = type(default_storage).__name__
    configured = getattr(settings, 'USE_S3_MEDIA', False)
    payload = {
        'ok': False,
        'configured_s3': configured,
        'backend': backend,
        'bucket': os.environ.get('AWS_STORAGE_BUCKET_NAME') or None,
        'endpoint_host': None,
        'region': os.environ.get('AWS_S3_REGION_NAME') or None,
        'stage': None,
        'error_type': None,
        'error_code': None,
        'error_message': None,
    }

    endpoint = os.environ.get('AWS_S3_ENDPOINT_URL')
    if endpoint:
        payload['endpoint_host'] = endpoint.split('://', 1)[-1].split('/', 1)[0]

    name = f'healthcheck/probe-{uuid.uuid4().hex}.txt'
    created = False
    try:
        payload['stage'] = 'save'
        stored = default_storage.save(name, ContentFile(b'storage probe'))
        created = True

        payload['stage'] = 'url'
        url = default_storage.url(stored)
        payload['signed_url'] = 'X-Amz-Signature' in url

        payload['stage'] = 'read'
        with default_storage.open(stored, 'rb') as fh:
            data = fh.read()
        payload['bytes_read'] = len(data)

        payload['ok'] = data == b'storage probe'
        payload['stage'] = 'done'
    except Exception as exc:  # noqa: BLE001 - diagnostic endpoint reports anything
        logger.exception('Storage health check failed')
        code, message = _boto_error_details(exc)
        payload['error_type'] = type(exc).__name__
        payload['error_code'] = code
        payload['error_message'] = (message or str(exc))[:500]
    finally:
        if created:
            try:
                if default_storage.exists(name):
                    default_storage.delete(name)
            except Exception:  # noqa: BLE001
                logger.exception('Could not delete storage probe object')

    return JsonResponse(payload)


def handler403(request, exception=None):
    return render(request, '403.html', status=403)
