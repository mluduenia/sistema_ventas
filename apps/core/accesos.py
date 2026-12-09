"""Accesos rápidos del dashboard según el modo de trabajo del negocio.

El armado base por rol vive en la vista; acá se lo adapta al modelo elegido:
  - Salón con mesas: el mozo y el cajero entran por «Salón»; el Punto de Venta
    directo queda solo para quienes administran (igual que el menú lateral).
  - Cocina / take away: el Punto de Venta se presenta como mostrador.
"""

ROLES_GESTION = ('superadmin', 'admin', 'gerente', 'supervisor')
ROLES_SIN_SALON = ('repartidor', 'deposito')


def _es_pos(acceso):
    return acceso['url'] == 'ventas:pos'


def adaptar_accesos(accesos, rol, salon=False, cocina=False):
    accesos = list(accesos)
    if salon and rol not in ROLES_SIN_SALON:
        if rol not in ROLES_GESTION:
            accesos = [a for a in accesos if not _es_pos(a)]
        entrada = {'titulo': 'Salón', 'url': 'ventas:salon', 'icono': 'fa-utensils', 'color': 'success',
                   'desc': 'Mesas, pedidos y cobro' if rol in ('cajero',) or rol in ROLES_GESTION else 'Abrir mesas y cargar pedidos'}
        accesos.insert(0, entrada)
        if rol in ROLES_GESTION:
            accesos.insert(2, {'titulo': 'Salones y Mesas', 'url': 'salon:administrar', 'icono': 'fa-chair',
                               'color': 'info', 'desc': 'Armar salones, zonas y mesas'})
            accesos.insert(3, {'titulo': 'Impresión de comandas', 'url': 'salon:estacion_impresion', 'icono': 'fa-print',
                               'color': 'dark', 'desc': 'Respaldo de impresoras'})
    elif cocina:
        for a in accesos:
            if _es_pos(a):
                a.update({'titulo': 'Take Away / Mostrador', 'icono': 'fa-shopping-bag', 'desc': 'Pedidos para llevar y cocina'})
    if rol in ROLES_GESTION:
        accesos.append({'titulo': 'Resumen de ventas', 'url': 'core:resumen_ventas', 'icono': 'fa-chart-line',
                        'color': 'primary', 'desc': 'Ventas del día y cuentas corrientes'})
    return accesos


def aplicar_preferencias(accesos, pref):
    """Devuelve (visibles, ocultos) según el orden y los ocultos que eligió el usuario.
    Los accesos nuevos que el usuario no conocía aparecen al final."""
    for a in accesos:
        a['clave'] = a['url']
    if pref is None:
        return accesos, []
    por_clave = {a['clave']: a for a in accesos}
    ordenados = [por_clave[c] for c in pref.orden if c in por_clave]
    ordenados += [a for a in accesos if a['clave'] not in pref.orden]
    ocultos = set(pref.ocultos)
    return [a for a in ordenados if a['clave'] not in ocultos], [a for a in ordenados if a['clave'] in ocultos]
