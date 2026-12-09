"""Root URL configuration for PharmaFlow."""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views

from config.views import health, storage_health

urlpatterns = [
    path('admin/', admin.site.urls),
    path('health/', health, name='health'),
    path('health/storage/', storage_health, name='storage_health'),

    # Authentication
    path('login/', auth_views.LoginView.as_view(
        template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # App URLs
    path('', include('dashboard.urls')),
    path('inventory/', include('inventory.urls')),
    path('suppliers/', include('suppliers.urls')),
    path('sales/', include('sales.urls')),
    path('prescriptions/', include('prescriptions.urls')),




    path('reports/', include('reports.urls')),

]

handler403 = 'config.views.handler403'

# Local development serves uploads from disk. In production media lives in
# object storage (private bucket + signed URLs), so Django never proxies it.
if settings.DEBUG and not getattr(settings, 'USE_S3_MEDIA', False):
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
