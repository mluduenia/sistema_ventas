from django.urls import include, path
from . import views

app_name = 'ventas'

urlpatterns = [
    path('historial/', views.lista_ventas_view, name='lista_ventas'),
    path('pos/', views.pos_view, name='pos'),
    path('salon/', views.salon_view, name='salon'),
    path('buscar-producto-ajax/', views.buscar_producto_ajax, name='buscar_producto_ajax'),
    path('procesar-venta-ajax/', views.procesar_venta_ajax, name='procesar_venta_ajax'),
    path('caja/abrir/', views.abrir_caja, name='abrir_caja'),
    path('caja/cerrar/', views.cerrar_caja, name='cerrar_caja'),
    path('cliente/crear/', views.crear_cliente, name='crear_cliente'),
    path('comprobante/<int:venta_id>/ticket/', views.comprobante_ticket, name='comprobante_ticket'),
    path('comprobante/<int:venta_id>/factura/', views.comprobante_factura, name='comprobante_factura'),
    path('enviar-email/<int:venta_id>/', views.enviar_email_comprobante, name='enviar_email_comprobante'),
    path('reportes/', views.reportes_view, name='reportes'),
    path('mis-pedidos/', views.mis_pedidos_view, name='mis_pedidos'),
    path('marcar-entregado/<int:venta_id>/', views.marcar_entregado_ajax, name='marcar_entregado'),
    path('entrega/<int:venta_id>/', views.detalle_entrega_view, name='detalle_entrega'),
    path('consultar-padron/', views.consultar_padron_ajax, name='consultar_padron'),
    path('anular-venta/<int:venta_id>/', views.anular_venta_ajax, name='anular_venta'),
    path('remitos-pendientes/', views.remitos_pendientes_view, name='remitos_pendientes'),
    path('cuentas-corrientes/', views.cuentas_corrientes_view, name='cuentas_corrientes'),
    path('cuentas-corrientes/<int:cliente_id>/', views.cuenta_corriente_cliente_view, name='cuenta_corriente_cliente'),
    path('cuentas-corrientes/<int:cliente_id>/registrar-pago/', views.registrar_pago_view, name='registrar_pago'),
    path('obtener-detalles-remitos/', views.obtener_detalles_remitos_ajax, name='obtener_detalles_remitos'),
    path('repartidores/', views.lista_repartidores_view, name='lista_repartidores'),
    path('repartidores/crear/', views.crear_repartidor_view, name='crear_repartidor'),
    path('repartidores/<int:repartidor_id>/editar/', views.editar_repartidor_view, name='editar_repartidor'),
    path('marcar-entregado-admin/<int:venta_id>/', views.marcar_entregado_admin_ajax, name='marcar_entregado_admin'),
    path('repartidores/<int:repartidor_id>/baja/', views.dar_baja_repartidor_view, name='dar_baja_repartidor'),
    path('repartidores/<int:repartidor_id>/reactivar/', views.reactivar_repartidor_view, name='reactivar_repartidor'),
    path('clientes/', views.lista_clientes_view, name='lista_clientes'),
    path('clientes/<int:cliente_id>/ficha/', views.ficha_cliente_view, name='ficha_cliente'),
    path('informe-x/', views.informe_x_view, name='informe_x'),
    path('informe/<int:informe_id>/imprimir/', views.imprimir_informe_view, name='imprimir_informe'),
    path('informes/', views.lista_informes_view, name='lista_informes'),
    path('ticket-texto/<int:venta_id>/', views.ticket_texto_ajax, name='ticket_texto_ajax'),

    # 🔽 CORREGIDO: sin "ventas/" al principio
    path('<int:venta_id>/facturar/', views.facturar_venta_existente, name='facturar_venta_existente'),
    path('<int:venta_id>/rendir/', views.rendir_venta, name='rendir_venta'),
    path('repartidores/<int:repartidor_id>/pendientes/', views.repartidor_pendientes_view, name='repartidor_pendientes'),
    path('repartidores/<int:repartidor_id>/rendir-todos/', views.rendir_todos_repartidor, name='rendir_todos_repartidor'),
    path('repartidores-con-deuda/', views.repartidores_con_deuda_view, name='repartidores_con_deuda'),
    path('precuenta/ajax/', views.generar_precuenta_ajax, name='generar_precuenta_ajax'),
    path('precuenta/cerrar/<int:venta_id>/', views.cerrar_precuenta_ajax, name='cerrar_precuenta_ajax'),
    path('precuenta/<int:venta_id>/', views.imprimir_precuenta, name='imprimir_precuenta'),
    
]