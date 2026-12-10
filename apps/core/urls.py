from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('manifest.webmanifest', views.manifest_pwa, name='manifest_pwa'),
    path('sw.js', views.service_worker, name='service_worker'),
    path('accesos/guardar/', views.accesos_guardar, name='accesos_guardar'),
    path('resumen-ventas/', views.resumen_ventas, name='resumen_ventas'),  # Ruta vacía para la raíz del sitio
]