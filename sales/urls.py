from django.urls import path
from . import views

app_name = 'sales'

urlpatterns = [
    path('', views.sale_list, name='sale_list'),
    path('<int:pk>/', views.sale_detail, name='sale_detail'),
    path('<int:pk>/pdf/', views.sale_pdf, name='sale_pdf'),
    path('new/', views.sale_create, name='sale_create'),
    path('api/medicine-search/', views.medicine_search_api, name='medicine_search_api'),
    path('api/medicine-batches/<int:medicine_pk>/', views.medicine_batches_api, name='medicine_batches_api'),
]
