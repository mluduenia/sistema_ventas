"""Qué grupo e ítem del menú lateral corresponde a la pantalla actual.

Se resuelve por nombre de URL (no por pedazos de la ruta), así una pantalla
nueva no enciende por error otro ítem del menú.
"""

# (namespace, prefijos del nombre de url, grupo, ítem). Se evalúan en orden.
REGLAS = (
    ('core', ('dashboard',), 'dashboard', 'dashboard'),

    ('ventas', ('mis_pedidos', 'detalle_entrega', 'marcar_entregado'), 'pedidos', 'mis_pedidos'),
    ('ventas', ('pos', 'procesar_venta', 'buscar_producto', 'abrir_caja', 'precuenta', 'generar_precuenta',
                'cerrar_precuenta', 'imprimir_precuenta', 'consultar_padron'), 'ventas', 'pos'),
    ('ventas', ('salon',), 'ventas', 'salon'),
    ('ventas', ('lista_ventas', 'comprobante', 'enviar_email', 'anular_venta', 'facturar_venta',
                'ticket_texto'), 'ventas', 'historial'),
    ('ventas', ('cuentas_corrientes', 'cuenta_corriente', 'registrar_pago'), 'ventas', 'cuentas'),
    ('ventas', ('lista_clientes', 'ficha_cliente', 'crear_cliente'), 'ventas', 'clientes'),
    ('ventas', ('cerrar_caja',), 'ventas', 'caja'),
    ('ventas', ('lista_informes', 'informe_x', 'imprimir_informe'), 'ventas', 'informes'),

    ('ventas', ('remitos_pendientes', 'rendir_venta', 'obtener_detalles_remitos',
                'marcar_entregado_admin'), 'reparto', 'remitos'),
    ('ventas', ('repartidores_con_deuda', 'repartidor_pendientes', 'rendir_todos'), 'reparto', 'deuda'),
    ('ventas', ('lista_repartidores', 'crear_repartidor', 'editar_repartidor', 'dar_baja_repartidor',
                'reactivar_repartidor'), 'reparto', 'repartidores'),

    ('ventas', ('reportes',), 'reportes', 'reportes'),
    ('core', ('resumen_ventas',), 'reportes', 'reportes'),

    ('productos', ('lista_productos', 'crear_producto', 'editar_producto', 'eliminar_producto',
                   'reactivar_producto', 'cargar_stock', 'api_lotes'), 'productos', 'productos'),
    ('productos', ('movimientos_stock',), 'productos', 'movimientos'),
    ('productos', ('alertas_vencimiento',), 'productos', 'alertas'),
    ('productos', ('lista_categorias', 'crear_categoria', 'editar_categoria', 'eliminar_categoria'),
     'productos', 'categorias'),
    ('productos', ('lista_proveedores', 'crear_proveedor', 'editar_proveedor', 'eliminar_proveedor'),
     'productos', 'proveedores'),
    ('productos', ('lista_listas_precio', 'crear_lista_precio', 'editar_lista_precio',
                   'eliminar_lista_precio', 'precios_lista'), 'productos', 'listas'),

    ('configuracion', ('configuracion_general',), 'admin', 'empresa'),
    ('configuracion', ('modulos_negocio',), 'admin', 'modulos'),
    ('configuracion', ('lista_sucursales', 'crear_sucursal', 'editar_sucursal', 'stock_por_sucursal'),
     'admin', 'sucursales'),
    ('configuracion', ('lista_impresoras', 'crear_impresora', 'editar_impresora', 'eliminar_impresora'),
     'admin', 'impresoras'),
    ('configuracion', ('auditoria',), 'admin', 'auditoria'),
    ('configuracion', ('',), 'admin', ''),

    ('usuarios', ('lista_usuarios', 'crear_usuario', 'editar_usuario', 'dar_baja_usuario',
                  'reactivar_usuario', 'gestion_usuarios'), 'admin', 'usuarios'),
    ('salon', ('estacion_impresion', 'cola_'), 'ventas', 'estacion'),
    ('salon', ('mesa', 'cuenta_', 'productos_ajax'), 'ventas', 'salon'),
    ('salon', ('',), 'admin', 'salones'),
)


def resolver_menu(namespace, url_name):
    for ns, prefijos, grupo, item in REGLAS:
        if ns != namespace:
            continue
        for p in prefijos:
            if p == '' or (url_name or '').startswith(p):
                return grupo, item
    return '', ''


def menu_activo(request):
    """Context processor: expone `menu_grupo` y `menu_item` a las plantillas."""
    match = getattr(request, 'resolver_match', None)
    if not match:
        return {'menu_grupo': '', 'menu_item': ''}
    grupo, item = resolver_menu(match.namespace, match.url_name)
    return {'menu_grupo': grupo, 'menu_item': item}
