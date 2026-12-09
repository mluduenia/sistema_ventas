from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('accesos/guardar/', views.accesos_guardar, name='accesos_guardar'),
    path('resumen-ventas/', views.resumen_ventas, name='resumen_ventas'),  # Ruta vacía para la raíz del sitio
]