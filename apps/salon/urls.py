from django.urls import path

from . import views

app_name = 'salon'

urlpatterns = [
    path('', views.administrar, name='administrar'),
    # --- operación ---
    path('mesa/<int:pk>/', views.mesa, name='mesa'),
    path('plano/<int:salon_id>/guardar/', views.plano_guardar, name='plano_guardar'),
    path('productos/', views.productos_ajax, name='productos_ajax'),
    path('cuenta/<int:pk>/estado/', views.cuenta_estado, name='cuenta_estado'),
    path('cuenta/<int:pk>/agregar/', views.cuenta_agregar, name='cuenta_agregar'),
    path('cuenta/<int:pk>/item/<int:item_id>/', views.cuenta_item, name='cuenta_item'),
    path('cuenta/<int:pk>/anular/', views.cuenta_anular, name='cuenta_anular'),
    # --- precuenta ---
    path('cuenta/<int:pk>/precuenta/pedir/', views.cuenta_pedir_precuenta, name='cuenta_pedir_precuenta'),
    path('cuenta/<int:pk>/precuenta/reabrir/', views.cuenta_reabrir, name='cuenta_reabrir'),
    path('cuenta/<int:pk>/precuenta/texto/', views.cuenta_precuenta_texto, name='cuenta_precuenta_texto'),
    path('cuenta/<int:pk>/precuenta/pantalla/', views.cuenta_precuenta_pantalla, name='cuenta_precuenta_pantalla'),
    path('cuenta/<int:pk>/precuenta/reimprimir/', views.cuenta_precuenta_reimprimir, name='cuenta_precuenta_reimprimir'),
    path('cuenta/<int:pk>/precuenta/servidor/', views.cuenta_precuenta_servidor, name='cuenta_precuenta_servidor'),
    path('cuenta/<int:pk>/precuenta/impresa/', views.cuenta_precuenta_impresa, name='cuenta_precuenta_impresa'),
    # --- cocina ---
    path('cuenta/<int:pk>/cocina/', views.cuenta_enviar_cocina, name='cuenta_enviar_cocina'),
    path('impresion/', views.estacion_impresion, name='estacion_impresion'),
    path('impresion/pendientes/', views.cola_pendientes, name='cola_pendientes'),
    path('impresion/<int:pk>/marcar/', views.cola_marcar, name='cola_marcar'),
    # --- administración ---
    path('salones/crear/', views.crear_salon, name='crear_salon'),
    path('salones/<int:pk>/editar/', views.editar_salon, name='editar_salon'),
    path('salones/<int:pk>/eliminar/', views.eliminar_salon, name='eliminar_salon'),
    path('salones/<int:salon_id>/zonas/crear/', views.crear_zona, name='crear_zona'),
    path('zonas/<int:pk>/editar/', views.editar_zona, name='editar_zona'),
    path('zonas/<int:pk>/eliminar/', views.eliminar_zona, name='eliminar_zona'),
    path('zonas/<int:zona_id>/mesas/crear/', views.crear_mesa, name='crear_mesa'),
    path('mesas/<int:pk>/editar/', views.editar_mesa, name='editar_mesa'),
    path('mesas/<int:pk>/eliminar/', views.eliminar_mesa, name='eliminar_mesa'),
]
