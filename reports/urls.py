from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.report_list, name='list'),
    path('inventory/', views.inventory_report, name='inventory'),
    path('inventory/csv/', views.inventory_export_csv, name='inventory_csv'),
    path('<int:pk>/', views.report_detail, name='detail'),
    path('generate/', views.report_generate, name='generate'),
    path('<int:pk>/csv/', views.report_export_csv, name='export_csv'),
]
