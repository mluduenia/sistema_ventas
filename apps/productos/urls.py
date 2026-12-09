from django.urls import path
from . import views, views_listas

app_name = 'productos'

urlpatterns = [
    # Productos
    path('', views.lista_productos, name='lista_productos'),
    path('crear/', views.crear_producto, name='crear_producto'),
    path('editar/<int:pk>/', views.editar_producto, name='editar_producto'),
    path('eliminar/<int:pk>/', views.eliminar_producto, name='eliminar_producto'),

    # Categorías / Rubros (AQUÍ ESTÁ LA RUTA QUE FALTABA)
    path('categorias/', views.lista_categorias, name='lista_categorias'),
    path('categorias/crear/', views.crear_categoria, name='crear_categoria'),
    path('categorias/editar/<int:pk>/', views.editar_categoria, name='editar_categoria'),
    path('categorias/eliminar/<int:pk>/', views.eliminar_categoria, name='eliminar_categoria'),

    # Proveedores
    path('proveedores/', views.lista_proveedores, name='lista_proveedores'),
    path('proveedores/crear/', views.crear_proveedor, name='crear_proveedor'),
    path('proveedores/editar/<int:pk>/', views.editar_proveedor, name='editar_proveedor'),
    path('proveedores/eliminar/<int:pk>/', views.eliminar_proveedor, name='eliminar_proveedor'),

    # Listas de precios (cartas)
    path('listas-precio/', views_listas.lista_listas_precio, name='lista_listas_precio'),
    path('listas-precio/crear/', views_listas.crear_lista_precio, name='crear_lista_precio'),
    path('listas-precio/<int:pk>/editar/', views_listas.editar_lista_precio, name='editar_lista_precio'),
    path('listas-precio/<int:pk>/eliminar/', views_listas.eliminar_lista_precio, name='eliminar_lista_precio'),
    path('listas-precio/<int:pk>/precios/', views_listas.precios_lista, name='precios_lista'),

    # Stock
    path('stock/movimientos/', views.movimientos_stock_view, name='movimientos_stock'),
    path('producto/<int:producto_id>/cargar-stock/', views.cargar_stock_sucursal_view, name='cargar_stock_sucursal'),
    path('producto/<int:pk>/reactivar/', views.reactivar_producto, name='reactivar_producto'),
    path('api/lotes/<int:producto_id>/', views.api_lotes_producto, name='api_lotes_producto'),
    path('alertas-vencimiento/', views.alertas_vencimiento_view, name='alertas_vencimiento'),
]