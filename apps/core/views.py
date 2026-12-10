from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Sum, Count, Q
from django.utils import timezone
from apps.ventas.models import Venta, DetalleVenta


def _accesos_base(rol, modulos):
    accesos = []

    if rol == 'repartidor':
        accesos = [
            {'titulo': 'Mis Pedidos', 'url': 'ventas:mis_pedidos', 'icono': 'fa-shipping-fast', 'color': 'warning', 'desc': 'Pedidos asignados'},
            {'titulo': 'Historial', 'url': 'ventas:lista_ventas', 'icono': 'fa-list-alt', 'color': 'primary', 'desc': 'Ver ventas'},
            {'titulo': 'Clientes', 'url': 'ventas:lista_clientes', 'icono': 'fa-users', 'color': 'info', 'desc': 'Gestionar clientes'},
        ]
        if modulos['cuenta_corriente']:
            accesos.append({'titulo': 'Cuentas Corrientes', 'url': 'ventas:cuentas_corrientes', 'icono': 'fa-hand-holding-usd', 'color': 'danger', 'desc': 'Saldos pendientes'})

    elif rol == 'cajero':
        accesos = [
            {'titulo': 'Punto de Venta', 'url': 'ventas:pos', 'icono': 'fa-cash-register', 'color': 'success', 'desc': 'Cobrar y facturar'} if modulos['punto_venta'] else None,
            {'titulo': 'Historial', 'url': 'ventas:lista_ventas', 'icono': 'fa-list-alt', 'color': 'primary', 'desc': 'Consultar ventas'},
            {'titulo': 'Arqueo / Cierre', 'url': 'ventas:cerrar_caja', 'icono': 'fa-calculator', 'color': 'warning', 'desc': 'Cerrar turno'} if modulos['punto_venta'] else None,
            {'titulo': 'Informes X / Z', 'url': 'ventas:lista_informes', 'icono': 'fa-file-invoice', 'color': 'dark', 'desc': 'Historial de cierres'} if modulos['punto_venta'] else None,
            {'titulo': 'Cuentas Corrientes', 'url': 'ventas:cuentas_corrientes', 'icono': 'fa-hand-holding-usd', 'color': 'danger', 'desc': 'Saldos pendientes'} if modulos['cuenta_corriente'] else None,
        ]
        accesos = [a for a in accesos if a]

    elif rol == 'mozo':
        accesos = []

    elif rol == 'vendedor':
        accesos = [
            {'titulo': 'Punto de Venta', 'url': 'ventas:pos', 'icono': 'fa-cash-register', 'color': 'success', 'desc': 'Cobrar y facturar'} if modulos['punto_venta'] else None,
            {'titulo': 'Historial', 'url': 'ventas:lista_ventas', 'icono': 'fa-list-alt', 'color': 'primary', 'desc': 'Ver ventas'},
            {'titulo': 'Remitos Pendientes', 'url': 'ventas:remitos_pendientes', 'icono': 'fa-file-invoice', 'color': 'warning', 'desc': 'Por facturar'} if modulos['reparto'] else None,
            {'titulo': 'Cuentas Corrientes', 'url': 'ventas:cuentas_corrientes', 'icono': 'fa-hand-holding-usd', 'color': 'danger', 'desc': 'Saldos pendientes'} if modulos['cuenta_corriente'] else None,
            {'titulo': 'Clientes', 'url': 'ventas:lista_clientes', 'icono': 'fa-users', 'color': 'info', 'desc': 'Gestionar clientes'},
            {'titulo': 'Reportes', 'url': 'ventas:reportes', 'icono': 'fa-chart-bar', 'color': 'secondary', 'desc': 'Estadísticas'},
        ]
        accesos = [a for a in accesos if a]

    else:  # superadmin / gerente
        accesos = [
            {'titulo': 'Punto de Venta', 'url': 'ventas:pos', 'icono': 'fa-cash-register', 'color': 'success', 'desc': 'Cobrar y facturar'} if modulos['punto_venta'] else None,
            {'titulo': 'Historial', 'url': 'ventas:lista_ventas', 'icono': 'fa-list-alt', 'color': 'primary', 'desc': 'Ver ventas'},
            {'titulo': 'Remitos Pendientes', 'url': 'ventas:remitos_pendientes', 'icono': 'fa-file-invoice', 'color': 'warning', 'desc': 'Por facturar'} if modulos['reparto'] else None,
            {'titulo': 'Cuentas Corrientes', 'url': 'ventas:cuentas_corrientes', 'icono': 'fa-hand-holding-usd', 'color': 'danger', 'desc': 'Saldos pendientes'} if modulos['cuenta_corriente'] else None,
            {'titulo': 'Clientes', 'url': 'ventas:lista_clientes', 'icono': 'fa-users', 'color': 'info', 'desc': 'Gestionar clientes'},
            {'titulo': 'Repartidores', 'url': 'ventas:lista_repartidores', 'icono': 'fa-motorcycle', 'color': 'warning', 'desc': 'Personal de reparto'} if modulos['reparto'] else None,
            {'titulo': 'Productos', 'url': 'productos:lista_productos', 'icono': 'fa-box', 'color': 'secondary', 'desc': 'Stock y precios'},
            {'titulo': 'Reportes', 'url': 'ventas:reportes', 'icono': 'fa-chart-bar', 'color': 'secondary', 'desc': 'Estadísticas'},
            {'titulo': 'Auditoría', 'url': 'configuracion:auditoria', 'icono': 'fa-history', 'color': 'dark', 'desc': 'Historial de acciones'},
            {'titulo': 'Configuración', 'url': 'configuracion:configuracion_general', 'icono': 'fa-cog', 'color': 'dark', 'desc': 'Datos de la empresa'},
        ]
        accesos = [a for a in accesos if a]
    return accesos


def _modulos_y_config():
    from apps.configuracion.models import EmpresaConfig
    config = EmpresaConfig.objects.first()
    modulos = {
        'punto_venta': config.modulo_punto_venta if config else True,
        'reparto': config.modulo_reparto if config else False,
        'cuenta_corriente': config.modulo_cuenta_corriente if config else True,
        'salon': config.modulo_salon if config else False,
    }
    return modulos, config


def _accesos_del_usuario(user):
    rol = 'superadmin' if user.is_superuser else (getattr(user, 'rol', '') or 'vendedor')
    modulos, config = _modulos_y_config()
    return _accesos_permitidos(_accesos_base(rol, modulos), rol, modulos, config)


def _accesos_permitidos(accesos, rol, modulos, config):
    from .accesos import adaptar_accesos
    return adaptar_accesos(accesos, rol, salon=modulos['salon'], cocina=bool(config and config.modulo_cocina))


@login_required
def dashboard(request):
    """Dashboard con KPIs, accesos rápidos por rol, alertas y últimas ventas paginadas."""

    user = request.user
    rol = 'superadmin' if user.is_superuser else (getattr(user, 'rol', '') or 'vendedor')

    # ============================================================
    # MÓDULOS ACTIVOS
    # ============================================================
    from apps.configuracion.models import EmpresaConfig
    config = EmpresaConfig.objects.first()
    modulos = {
        'punto_venta': config.modulo_punto_venta if config else True,
        'preventa': config.modulo_preventa if config else False,
        'reparto': config.modulo_reparto if config else False,
        'cuenta_corriente': config.modulo_cuenta_corriente if config else True,
        'multi_sucursal': config.modulo_multi_sucursal if config else False,
        'deposito': config.modulo_deposito if config else False,
        'salon': config.modulo_salon if config else False,
    }

    # ============================================================
    # 🔽 ALERTAS POR ROL
    # ============================================================
    from apps.alertas.models import Alerta

    alertas = Alerta.objects.filter(
        leida=False,
    ).filter(
        Q(usuario=user) |
        Q(rol=rol) |
        Q(usuario__isnull=True, rol__isnull=True)
    ).order_by('-creada')[:10]

    # ============================================================
    # ACCESOS RÁPIDOS SEGÚN ROL
    # ============================================================
    accesos = _accesos_base(rol, modulos)
    accesos = _accesos_permitidos(accesos, rol, modulos, config)
    from .accesos import aplicar_preferencias
    from .models import PreferenciaAccesos
    accesos, accesos_ocultos = aplicar_preferencias(accesos, PreferenciaAccesos.objects.filter(usuario=user).first())

    # ============================================================
    # KPIs CONTEXTUALES SEGÚN ROL
    # ============================================================
    hoy = timezone.now().date()
    kpis = {}

    if rol == 'repartidor':
        kpis = {
            'pedidos_pendientes': Venta.objects.filter(
                repartidor=user, estado='PENDIENTE_ENTREGA'
            ).count(),
            'entregados_hoy': Venta.objects.filter(
                repartidor=user, estado='ENTREGADO', fecha_entrega__date=hoy
            ).count(),
        }

    # ============================================================
    # TURNO ACTIVO (si aplica)
    # ============================================================
    turno_activo = None
    if modulos['punto_venta']:
        from apps.ventas.models import CajaTurno
        turno_activo = CajaTurno.objects.filter(
            vendedor=user, estado='ABIERTA'
        ).select_related('sucursal').first()

    context = {
        # Alertas
        'alertas': alertas,

        # Nuevos
        'rol': rol,
        'modulos': modulos,
        'accesos': accesos,
        'accesos_ocultos': accesos_ocultos,
        'kpis': kpis,
        'turno_activo': turno_activo,
    }

    return render(request, 'dashboard.html', context)


@login_required
def resumen_ventas(request):
    """Resumen de ventas: lo del día, cuentas corrientes, totales y últimas ventas.
    Antes estaba en el dashboard principal; ahora vive aparte (Reportes / Stats)."""
    if not request.user.puede_ver_reportes:
        from django.contrib import messages
        from django.shortcuts import redirect
        messages.error(request, 'No tenés permisos para ver el resumen de ventas.')
        return redirect('core:dashboard')

    user = request.user
    rol = 'superadmin' if user.is_superuser else (getattr(user, 'rol', '') or 'vendedor')
    hoy = timezone.now().date()
    ventas_hoy = Venta.objects.filter(
        fecha__date=hoy, es_nota_credito=False
    ).exclude(estado='CANCELADO')

    if rol != 'superadmin' and getattr(user, 'sucursal_id', None):
        ventas_hoy = ventas_hoy.filter(sucursal_id=user.sucursal_id)

    cc_pendiente = Venta.objects.filter(
        estado_cobro__in=['PENDIENTE', 'PARCIAL'],
        es_nota_credito=False,
    ).exclude(estado='CANCELADO')

    if rol != 'superadmin' and getattr(user, 'sucursal_id', None):
        cc_pendiente = cc_pendiente.filter(sucursal_id=user.sucursal_id)

    kpis = {
        'ventas_hoy': ventas_hoy.aggregate(t=Sum('total'))['t'] or 0,
        'operaciones_hoy': ventas_hoy.count(),
        'cc_total': cc_pendiente.aggregate(t=Sum('saldo_pendiente'))['t'] or 0,
        'cc_clientes': cc_pendiente.filter(cliente__isnull=False).values('cliente').distinct().count(),
    }


    # ============================================================
    # KPIs GLOBALES
    # ============================================================
    total_recaudado = Venta.objects.aggregate(total=Sum('total'))['total'] or 0.0
    cantidad_ventas = Venta.objects.count()

    vendedor_top = (
        Venta.objects.filter(vendedor__isnull=False)
        .values('vendedor__username', 'vendedor__first_name', 'vendedor__last_name')
        .annotate(total_ventas=Count('id'))
        .order_by('-total_ventas')
        .first()
    )

    nombre_vendedor_top = None
    ventas_vendedor_top = 0
    if vendedor_top:
        nombre = f"{vendedor_top.get('vendedor__first_name', '')} {vendedor_top.get('vendedor__last_name', '')}".strip()
        nombre_vendedor_top = nombre if nombre else vendedor_top.get('vendedor__username')
        ventas_vendedor_top = vendedor_top.get('total_ventas', 0)
    elif cantidad_ventas > 0:
        nombre_vendedor_top = user.first_name if user.first_name else user.username
        ventas_vendedor_top = cantidad_ventas

    producto_top = (
        DetalleVenta.objects.values('producto__nombre')
        .annotate(total_vendido=Sum('cantidad'))
        .order_by('-total_vendido')
        .first()
    )

    # ============================================================
    # ÚLTIMAS VENTAS PAGINADAS
    # ============================================================
    ventas_qs = Venta.objects.select_related('cliente', 'vendedor').order_by('-fecha')
    paginator = Paginator(ventas_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'core/resumen_ventas.html', {
        'kpis': kpis,
        'total_recaudado': total_recaudado,
        'cantidad_ventas': cantidad_ventas,
        'nombre_vendedor_top': nombre_vendedor_top,
        'ventas_vendedor_top': ventas_vendedor_top,
        'producto_top': producto_top,
        'page_obj': page_obj,
    })


@login_required
def accesos_guardar(request):
    """Guarda el orden y los accesos ocultos del usuario. Solo acepta accesos que le corresponden."""
    import json
    from django.http import JsonResponse
    from .accesos import adaptar_accesos
    from .models import PreferenciaAccesos
    if request.method != 'POST':
        return JsonResponse({'ok': False}, status=405)
    try:
        d = json.loads(request.body or '{}')
    except ValueError:
        return JsonResponse({'ok': False, 'error': 'Datos inválidos.'}, status=400)
    user = request.user
    if d.get('restablecer'):
        PreferenciaAccesos.objects.filter(usuario=user).delete()
        return JsonResponse({'ok': True})
    # Se valida contra el listado real del usuario (no se puede inventar un acceso).
    desde_dashboard = _accesos_del_usuario(user)
    validas = {a['url'] for a in desde_dashboard}
    orden = [c for c in d.get('orden', []) if c in validas]
    ocultos = [c for c in d.get('ocultos', []) if c in validas]
    PreferenciaAccesos.objects.update_or_create(usuario=user, defaults={'orden': orden, 'ocultos': ocultos})
    return JsonResponse({'ok': True})


# ============================================================
# APP INSTALABLE (PWA)
# ============================================================
def manifest_pwa(request):
    """Manifiesto para instalar el sistema como app (ventana propia, sin barra del navegador)."""
    from django.http import JsonResponse
    from django.templatetags.static import static
    from apps.configuracion.models import EmpresaConfig
    cfg = EmpresaConfig.objects.first()
    nombre = (cfg.nombre_fantasia if cfg and cfg.nombre_fantasia else None) or 'Sistema de Ventas'
    datos = {
        'name': nombre,
        'short_name': nombre[:12],
        'description': 'Punto de venta y gestión',
        'start_url': '/',
        'scope': '/',
        'display': 'standalone',
        'background_color': '#0b1120',
        'theme_color': '#0d6efd',
        'lang': 'es-AR',
        'icons': [
            {'src': static('pwa/icon-192.png'), 'sizes': '192x192', 'type': 'image/png'},
            {'src': static('pwa/icon-512.png'), 'sizes': '512x512', 'type': 'image/png'},
            {'src': static('pwa/icon-maskable-512.png'), 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'},
        ],
    }
    r = JsonResponse(datos, json_dumps_params={'ensure_ascii': False})
    r['Content-Type'] = 'application/manifest+json'
    return r


def service_worker(request):
    """Service worker mínimo. No guarda nada en caché: el sistema siempre trabaja con datos en vivo
    (ventas, stock, mesas). Solo existe para que el navegador permita instalar la app."""
    from django.http import HttpResponse
    js = (
        "self.addEventListener('install', () => self.skipWaiting());\n"
        "self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));\n"
        "self.addEventListener('fetch', () => {});\n"
    )
    r = HttpResponse(js, content_type='application/javascript')
    r['Service-Worker-Allowed'] = '/'
    r['Cache-Control'] = 'no-cache'
    return r
