from django.http import JsonResponse
from django.shortcuts import render


def health(request):
    """Lightweight liveness probe for Render / uptime monitors."""
    return JsonResponse({'status': 'ok'})


def handler403(request, exception=None):
    return render(request, '403.html', status=403)
