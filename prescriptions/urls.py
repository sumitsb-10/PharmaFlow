from django.urls import path
from . import views

app_name = 'prescriptions'

urlpatterns = [
    path('', views.prescription_list, name='prescription_list'),
    path('<int:pk>/', views.prescription_detail, name='prescription_detail'),
    path('upload/', views.prescription_upload, name='prescription_upload'),
    path('<int:pk>/edit/', views.prescription_edit, name='prescription_edit'),
    path('<int:pk>/delete/', views.prescription_delete, name='prescription_delete'),
]
