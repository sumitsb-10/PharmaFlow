from django.urls import path
from . import views

app_name = 'inventory'

urlpatterns = [
    path('', views.medicine_list, name='medicine_list'),
    path('alerts/', views.alerts, name='alerts'),
    path('medicine/<int:pk>/', views.medicine_detail, name='medicine_detail'),
    path('medicine/add/', views.medicine_create, name='medicine_create'),
    path('medicine/<int:pk>/edit/', views.medicine_edit, name='medicine_edit'),
    path('medicine/<int:pk>/delete/', views.medicine_delete, name='medicine_delete'),
    path('medicine/<int:pk>/restore/', views.medicine_restore, name='medicine_restore'),
    path('categories/', views.category_list, name='category_list'),
    path('category/add/', views.category_create, name='category_create'),
    path('batch/add/<int:medicine_pk>/', views.batch_create, name='batch_create'),
    path('batch/<int:pk>/edit/', views.batch_edit, name='batch_edit'),
    path('batch/<int:pk>/adjust/', views.batch_adjust, name='batch_adjust'),
]
