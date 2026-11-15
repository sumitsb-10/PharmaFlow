from django.urls import path
from . import views

app_name = 'suppliers'

urlpatterns = [
    path('', views.supplier_list, name='supplier_list'),
    path('<int:pk>/', views.supplier_detail, name='supplier_detail'),
    path('add/', views.supplier_create, name='supplier_create'),
    path('<int:pk>/edit/', views.supplier_edit, name='supplier_edit'),
    path('<int:pk>/delete/', views.supplier_delete, name='supplier_delete'),
    path('purchases/', views.purchase_list, name='purchase_list'),
    path('purchase/<int:pk>/', views.purchase_detail, name='purchase_detail'),
    path('purchase/add/', views.purchase_create, name='purchase_create'),
    path('purchase/<int:pk>/receive/', views.purchase_receive, name='purchase_receive'),
]
