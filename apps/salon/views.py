import json
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.configuracion.audit import registrar_log
from apps.configuracion.models import EmpresaConfig, Sucursal

from .forms import MesaForm, SalonForm, ZonaForm
from apps.productos.models import Categoria, Producto

from . import servicios
from .models import Cuenta, ItemCuenta, Mesa, Salon, TrabajoImpresion, Zona


def _acceso(request):
    """Devuelve None si puede entrar; si no, la redirección que corresponde."""
    config = EmpresaConfig.objects.first()
    if not (config and config.modulo_salon):
        messages.info(request, 'El módulo Salón no está activado. Se activa en Configuración > Módulos de Negocio.')
        return redirect('core:dashboard')
    if not (request.user.is_superuser or getattr(request.user, 'rol', '') in ('admin', 'gerente')):
        messages.error(request, 'No tenés permisos para administrar el salón.')
        return redirect('core:dashboard')
    return None


def _clave_mesa(m):
    # orden manual primero; después números en orden natural (2 antes que 10)
    return (m.orden, 0 if m.nombre.isdigit() else 1, int(m.nombre) if m.nombre.isdigit() else 0, m.nombre.lower())


@login_required
def administrar(request):
    r = _acceso(request)
    if r:
        return r
    sucursales = list(Sucursal.objects.filter(activa=True))
    filtro = request.GET.get('sucursal', '')
    qs = Salon.objects.select_related('sucursal').prefetch_related('zonas__mesas')
    if filtro.isdigit():
        qs = qs.filter(sucursal_id=int(filtro))
    salones = []
    for s in qs.order_by('sucursal__nombre', 'orden', 'nombre'):
        zonas = []
        for z in s.zonas.all():
            zonas.append({'zona': z, 'mesas': sorted(z.mesas.all(), key=_clave_mesa)})
        salones.append({'salon': s, 'zonas': zonas})
    return render(request, 'salon/administrar.html', {
        'salones': salones, 'sucursales': sucursales, 'filtro': filtro,
        'hay_sin_sucursal': Salon.objects.filter(sucursal__isnull=True).exists(),
    })


def _formulario(request, form, titulo, objeto_txt, modelo, volver):
    """Alta/edición genérica. `form` ya viene armado (con o sin POST)."""
    if request.method == 'POST' and form.is_valid():
        nuevo = form.instance.pk is None
        obj = form.save()
        registrar_log(
            request, 'CREATE' if nuevo else 'UPDATE',
            f"{'Alta' if nuevo else 'Modificación'} de {objeto_txt}: {obj}",
            modelo=modelo, objeto_id=obj.pk,
        )
        messages.success(request, f"{objeto_txt.capitalize()} {'creado' if nuevo else 'guardado'}.")
        return redirect('salon:administrar')
    return render(request, 'salon/form.html', {'form': form, 'titulo': titulo, 'volver': volver})


# ---------------- Salones ----------------

@login_required
def crear_salon(request):
    r = _acceso(request)
    if r:
        return r
    inicial = request.GET.get('sucursal')
    form = SalonForm(request.POST or None, sucursal_inicial=int(inicial) if inicial and inicial.isdigit() else None)
    return _formulario(request, form, 'Nuevo salón', 'salón', 'Salon', 'salon:administrar')


@login_required
def editar_salon(request, pk):
    r = _acceso(request)
    if r:
        return r
    salon = get_object_or_404(Salon, pk=pk)
    form = SalonForm(request.POST or None, instance=salon)
    return _formulario(request, form, f'Editar salón: {salon.nombre}', 'salón', 'Salon', 'salon:administrar')


# ---------------- Zonas ----------------

@login_required
def crear_zona(request, salon_id):
    r = _acceso(request)
    if r:
        return r
    salon = get_object_or_404(Salon, pk=salon_id)
    zona = Zona(salon=salon)
    form = ZonaForm(request.POST or None, instance=zona, salon=salon)
    return _formulario(request, form, f'Nueva zona en {salon.nombre}', 'zona', 'Zona', 'salon:administrar')


@login_required
def editar_zona(request, pk):
    r = _acceso(request)
    if r:
        return r
    zona = get_object_or_404(Zona.objects.select_related('salon'), pk=pk)
    form = ZonaForm(request.POST or None, instance=zona)
    return _formulario(request, form, f'Editar zona: {zona.nombre}', 'zona', 'Zona', 'salon:administrar')


# ---------------- Mesas ----------------

@login_required
def crear_mesa(request, zona_id):
    r = _acceso(request)
    if r:
        return r
    zona = get_object_or_404(Zona.objects.select_related('salon'), pk=zona_id)
    form = MesaForm(request.POST or None, instance=Mesa(zona=zona), salon=zona.salon)
    return _formulario(request, form, f'Nueva mesa en {zona}', 'mesa', 'Mesa', 'salon:administrar')


@login_required
def editar_mesa(request, pk):
    r = _acceso(request)
    if r:
        return r
    mesa = get_object_or_404(Mesa.objects.select_related('zona__salon'), pk=pk)
    form = MesaForm(request.POST or None, instance=mesa)
    return _formulario(request, form, f'Editar mesa {mesa.etiqueta}', 'mesa', 'Mesa', 'salon:administrar')


# ---------------- Eliminar ----------------

def _eliminar(request, obj, que, modelo, bloqueo=None):
    if request.method == 'POST' and not bloqueo:
        texto = str(obj)
        pk = obj.pk
        obj.delete()
        registrar_log(request, 'DELETE', f"Baja de {que}: {texto}", modelo=modelo, objeto_id=pk)
        messages.success(request, f"{que.capitalize()} eliminado.")
        return redirect('salon:administrar')
    return render(request, 'salon/confirmar_borrado.html', {'objeto': obj, 'que': que, 'bloqueo': bloqueo})


@login_required
def eliminar_salon(request, pk):
    r = _acceso(request)
    if r:
        return r
    salon = get_object_or_404(Salon, pk=pk)
    bloqueo = None
    if salon.zonas.exists():
        bloqueo = "Este salón tiene zonas. Eliminá primero sus zonas, o desactivalo si solo querés ocultarlo."
    return _eliminar(request, salon, 'salón', 'Salon', bloqueo)


@login_required
def eliminar_zona(request, pk):
    r = _acceso(request)
    if r:
        return r
    zona = get_object_or_404(Zona, pk=pk)
    bloqueo = None
    if zona.mesas.exists():
        bloqueo = "Esta zona tiene mesas. Eliminá o movés primero sus mesas, o desactivala si solo querés ocultarla."
    return _eliminar(request, zona, 'zona', 'Zona', bloqueo)


@login_required
def eliminar_mesa(request, pk):
    r = _acceso(request)
    if r:
        return r
    mesa = get_object_or_404(Mesa, pk=pk)
    return _eliminar(request, mesa, 'mesa', 'Mesa')


# =====================================================================
#  OPERACIÓN DEL SALÓN: plano, apertura de mesa y cuenta
# =====================================================================

def _modulo_activo():
    config = EmpresaConfig.objects.first()
    return bool(config and config.modulo_salon)


def _acceso_operar(request, ajax=False):
    """None si puede operar; si no, la respuesta que corresponde."""
    if not _modulo_activo():
        if ajax:
            return JsonResponse({'ok': False, 'error': 'El módulo Salón no está activado.'}, status=403)
        messages.info(request, 'El módulo Salón no está activado. Se activa en Configuración > Módulos de Negocio.')
        return redirect('core:dashboard')
    if not servicios.puede_operar(request.user):
        if ajax:
            return JsonResponse({'ok': False, 'error': 'No tenés permisos para operar el salón.'}, status=403)
        messages.error(request, 'No tenés permisos para operar el salón.')
        return redirect('core:dashboard')
    return None


def _sucursal_elegida(request, sucursales):
    """Sucursal que se muestra: la pedida, la del usuario, o la primera con salones."""
    ids = [s.id for s in sucursales]
    pedida = request.GET.get('sucursal', '')
    if pedida.isdigit() and int(pedida) in ids:
        return next(s for s in sucursales if s.id == int(pedida))
    propia = getattr(request.user, 'sucursal_id', None)
    if propia in ids:
        return next(s for s in sucursales if s.id == propia)
    return sucursales[0] if sucursales else None


@login_required
def plano(request):
    """Pantalla principal del salón (Ventas > Salón): plano interactivo con el estado de cada mesa."""
    r = _acceso_operar(request)
    if r:
        return r
    sucursales = list(Sucursal.objects.filter(activa=True, salones__activo=True).distinct())
    suc = _sucursal_elegida(request, sucursales)
    salones_suc = list(Salon.objects.filter(sucursal=suc, activo=True)) if suc else []
    salon = None
    pedido = request.GET.get('salon', '')
    if pedido.isdigit():
        salon = next((s for s in salones_suc if s.id == int(pedido)), None)
    salon = salon or (salones_suc[0] if salones_suc else None)

    mesas, zonas_leyenda, precuentas = [], [], []
    ocupadas = 0
    if salon:
        colores = ['#0d6efd', '#6f42c1', '#d63384', '#fd7e14', '#198754', '#20c997', '#0dcaf0', '#6c757d']
        zonas = list(salon.zonas.filter(activa=True))
        color_de = {z.id: colores[i % len(colores)] for i, z in enumerate(zonas)}
        zonas_leyenda = [{'nombre': z.nombre, 'color': color_de[z.id]} for z in zonas]
        lista = sorted(Mesa.objects.filter(zona__in=zonas, activa=True).select_related('zona'), key=_clave_mesa)
        cuentas = {c.mesa_id: c for c in Cuenta.objects.filter(
            estado__in=Cuenta.ACTIVAS, mesa__zona__salon=salon).prefetch_related('items')}
        pos = servicios.posiciones_plano(lista)
        ahora = timezone.now()
        for m in lista:
            c = cuentas.get(m.id)
            ocupadas += 1 if c else 0
            mesas.append({
                'id': m.id, 'etiqueta': m.etiqueta, 'nombre': m.nombre, 'zona': m.zona.nombre, 'color': color_de[m.zona_id],
                'capacidad': m.capacidad, 'forma': m.forma, 'x': pos[m.id][0], 'y': pos[m.id][1],
                'ancho': servicios.ancho_mesa(m), 'ubicada': m.pos_x is not None,
                'estado': ('precuenta' if c.estado == Cuenta.PRECUENTA else 'ocupada') if c else 'libre',
                'total': float(c.total) if c else None,
                'minutos': int((ahora - c.abierta_en).total_seconds() // 60) if c else None,
                'comensales': c.comensales if c else None,
                'url': reverse('salon:mesa', args=[m.id]),
            })
    if suc and servicios.puede_cobrar(request.user):
        for c in Cuenta.objects.filter(estado=Cuenta.PRECUENTA, mesa__zona__salon__sucursal=suc
                                       ).select_related('mesa__zona__salon').prefetch_related('items').order_by('precuenta_pedida_en'):
            precuentas.append({'cuenta': c, 'total': c.total,
                               'espera': int((timezone.now() - (c.precuenta_pedida_en or c.abierta_en)).total_seconds() // 60)})
    puede_editar = request.user.is_superuser or getattr(request.user, 'rol', '') in ('admin', 'gerente', 'supervisor')
    return render(request, 'salon/plano.html', {
        'sucursales': sucursales, 'sucursal': suc, 'salones': salones_suc, 'salon': salon,
        'mesas': mesas, 'zonas_leyenda': zonas_leyenda, 'precuentas': precuentas,
        'ocupadas': ocupadas, 'total_mesas': len(mesas), 'puede_editar': puede_editar,
        'puede_admin': request.user.is_superuser or getattr(request.user, 'rol', '') in ('admin', 'gerente'),
    })


@login_required
@require_POST
def plano_guardar(request, salon_id):
    """Guarda las posiciones de las mesas tras arrastrarlas en el plano."""
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    if not (request.user.is_superuser or getattr(request.user, 'rol', '') in ('admin', 'gerente', 'supervisor')):
        return JsonResponse({'ok': False, 'error': 'No tenés permisos para editar el plano.'}, status=403)
    salon = Salon.objects.filter(pk=salon_id).first()
    if not salon:
        return JsonResponse({'ok': False, 'error': 'El salón no existe.'}, status=404)
    mesas = {m.id: m for m in Mesa.objects.filter(zona__salon=salon)}
    cambios = []
    for item in _body(request).get('mesas', []):
        m = mesas.get(item.get('id'))
        x, y = servicios.acotar(item.get('x')), servicios.acotar(item.get('y'))
        if m is None or x is None or y is None:
            continue
        m.pos_x, m.pos_y = round(x, 2), round(y, 2)
        cambios.append(m)
    if cambios:
        Mesa.objects.bulk_update(cambios, ['pos_x', 'pos_y'])
        registrar_log(request, 'UPDATE', f"Plano de «{salon.nombre}» actualizado ({len(cambios)} mesas)",
                      modelo='Salon', objeto_id=salon.pk)
    return JsonResponse({'ok': True, 'guardadas': len(cambios)})


@login_required
def mesa(request, pk):
    """Entrar a una mesa: si no tiene cuenta, ofrece abrirla; si la tiene, muestra la cuenta."""
    r = _acceso_operar(request)
    if r:
        return r
    m = get_object_or_404(Mesa.objects.select_related('zona__salon__sucursal'), pk=pk, activa=True)
    cuenta = Cuenta.objects.filter(mesa=m, estado__in=Cuenta.ACTIVAS).first()
    if cuenta is None and request.method == 'POST':
        try:
            comensales = max(1, int(request.POST.get('comensales') or 1))
        except ValueError:
            comensales = 1
        try:
            with transaction.atomic():
                cuenta = Cuenta.objects.create(mesa=m, comensales=comensales, abierta_por=request.user)
        except IntegrityError:  # alguien la abrió en el mismo instante
            cuenta = Cuenta.objects.filter(mesa=m, estado__in=Cuenta.ACTIVAS).first()
        else:
            registrar_log(request, 'CREATE', f"Apertura de {m.etiqueta} ({m.zona})", modelo='Cuenta', objeto_id=cuenta.pk)
        return redirect('salon:mesa', pk=m.pk)
    if cuenta is None:
        return render(request, 'salon/mesa_libre.html', {'mesa': m})
    return render(request, 'salon/cuenta.html', {
        'mesa': m, 'cuenta': cuenta,
        'categorias': Categoria.objects.all().order_by('nombre'),
        'hay_sin_rubro': Producto.objects.filter(activo=True, categoria__isnull=True).exists(),
        'puede_cobrar': servicios.puede_cobrar(request.user),
        'cocina': True,
    })


def _cuenta_abierta(pk):
    return Cuenta.objects.select_related('mesa__zona__salon__sucursal').filter(pk=pk, estado__in=Cuenta.ACTIVAS).first()


def _cuenta_cambio(cuenta):
    """Si ya se había impreso la precuenta y la cuenta cambió, hay que imprimirla de nuevo."""
    if cuenta.estado == Cuenta.PRECUENTA and cuenta.precuenta_impresa_en:
        cuenta.precuenta_impresa_en = None
        cuenta.save(update_fields=['precuenta_impresa_en'])


def _json_cuenta(cuenta):
    return JsonResponse({'ok': True, 'cuenta': servicios.serializar_cuenta(cuenta)})


def _body(request):
    try:
        return json.loads(request.body or '{}')
    except ValueError:
        return {}


@login_required
def cuenta_estado(request, pk):
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        return JsonResponse({'ok': False, 'error': 'La cuenta ya no está abierta.'}, status=404)
    return _json_cuenta(cuenta)


@login_required
@require_POST
def cuenta_agregar(request, pk):
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        return JsonResponse({'ok': False, 'error': 'La cuenta ya no está abierta.'}, status=404)
    d = _body(request)
    producto = Producto.objects.filter(pk=d.get('producto_id')).first()
    if not producto:
        return JsonResponse({'ok': False, 'error': 'Producto no encontrado.'}, status=404)
    try:
        cantidad = max(1, int(d.get('cantidad') or 1))
    except (TypeError, ValueError):
        cantidad = 1
    precio = servicios.precio_producto(producto, servicios.sucursal_de_mesa(cuenta.mesa))
    # Si ya hay una línea igual todavía sin enviar a cocina, se suma; si no, línea nueva.
    linea = cuenta.items.filter(producto=producto, precio_unitario=precio, nota='', enviado_cocina_en__isnull=True).first()
    if linea:
        linea.cantidad += cantidad
        linea.save(update_fields=['cantidad'])
    else:
        ItemCuenta.objects.create(
            cuenta=cuenta, producto=producto, cantidad=cantidad, precio_unitario=precio, agregado_por=request.user,
        )
    _cuenta_cambio(cuenta)
    return _json_cuenta(cuenta)


@login_required
@require_POST
def cuenta_item(request, pk, item_id):
    """Acciones sobre una línea: mas, menos, quitar, nota."""
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        return JsonResponse({'ok': False, 'error': 'La cuenta ya no está abierta.'}, status=404)
    item = cuenta.items.filter(pk=item_id).first()
    if not item:
        return JsonResponse({'ok': False, 'error': 'La línea ya no existe.'}, status=404)
    d = _body(request)
    accion = d.get('accion')
    enviado = bool(item.enviado_cocina_en)
    try:
        pedida = int(d.get('cantidad'))
    except (TypeError, ValueError):
        pedida = None
    baja = accion in ('menos', 'quitar') or (accion == 'set' and pedida is not None and pedida < item.cantidad)
    if baja and servicios.cuenta_bloqueada_para(request.user, cuenta):
        return JsonResponse({'ok': False, 'error': 'La precuenta ya se imprimió. Solo el cajero puede quitar o bajar pedidos.'}, status=403)
    if baja:
        registrar_log(request, 'DELETE', f"Mesa {cuenta.mesa.etiqueta}: se quitó/bajó {item.producto.nombre} (tenía {item.cantidad}"
                      f"{', ya enviado a cocina' if enviado else ''})", modelo='Cuenta', objeto_id=cuenta.pk)
    # Lo que ya salió a cocina solo lo pueden tocar quienes cobran (evita "se perdió" un plato).
    if enviado and accion in ('menos', 'quitar') and not servicios.puede_cobrar(request.user):
        return JsonResponse({'ok': False, 'error': 'Ese pedido ya salió a cocina. Pedile al cajero que lo quite.'}, status=403)
    if accion == 'mas' and not enviado:
        item.cantidad += 1
        item.save(update_fields=['cantidad'])
    elif accion == 'mas':
        # sumar sobre algo ya enviado crea una línea nueva (sale a cocina como pedido aparte)
        ItemCuenta.objects.create(
            cuenta=cuenta, producto=item.producto, cantidad=1, precio_unitario=item.precio_unitario,
            nota=item.nota, agregado_por=request.user,
        )
    elif accion == 'menos':
        if item.cantidad > 1:
            item.cantidad -= 1
            item.save(update_fields=['cantidad'])
        else:
            item.delete()
    elif accion == 'quitar':
        item.delete()
    elif accion == 'set':
        try:
            nueva = int(d.get('cantidad'))
        except (TypeError, ValueError):
            return JsonResponse({'ok': False, 'error': 'Cantidad inválida.'}, status=400)
        if nueva < 1:
            return JsonResponse({'ok': False, 'error': 'La cantidad mínima es 1. Para sacarlo usá el tacho.'}, status=400)
        if enviado and nueva < item.cantidad and not servicios.puede_cobrar(request.user):
            return JsonResponse({'ok': False, 'error': 'Ese pedido ya salió a cocina. Pedile al cajero que lo modifique.'}, status=403)
        if enviado and nueva > item.cantidad:
            ItemCuenta.objects.create(
                cuenta=cuenta, producto=item.producto, cantidad=nueva - item.cantidad, precio_unitario=item.precio_unitario,
                nota=item.nota, agregado_por=request.user,
            )
        else:
            item.cantidad = nueva
            item.save(update_fields=['cantidad'])
    elif accion == 'nota':
        item.nota = (d.get('nota') or '').strip()[:120]
        item.save(update_fields=['nota'])
    else:
        return JsonResponse({'ok': False, 'error': 'Acción desconocida.'}, status=400)
    _cuenta_cambio(cuenta)
    return _json_cuenta(cuenta)


@login_required
@require_POST
def cuenta_anular(request, pk):
    r = _acceso_operar(request)
    if r:
        return r
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        messages.info(request, 'La cuenta ya no estaba abierta.')
        return redirect('ventas:salon')
    if cuenta.items.exists() and not servicios.puede_cobrar(request.user):
        messages.error(request, 'Esta cuenta tiene pedidos. Solo el cajero puede anularla.')
        return redirect('salon:mesa', pk=cuenta.mesa_id)
    if servicios.cuenta_bloqueada_para(request.user, cuenta):
        messages.error(request, 'La precuenta ya se imprimió. Solo el cajero puede anular la cuenta.')
        return redirect('salon:mesa', pk=cuenta.mesa_id)
    detalle = '; '.join(f"{i.cantidad} x {i.producto.nombre}" for i in cuenta.items.select_related('producto')) or 'sin pedidos'
    cuenta.estado = Cuenta.ANULADA
    cuenta.cerrada_en = timezone.now()
    cuenta.save(update_fields=['estado', 'cerrada_en'])
    registrar_log(request, 'DELETE', f"Anulación de cuenta de {cuenta.mesa.etiqueta} ({detalle})", modelo='Cuenta', objeto_id=cuenta.pk)
    messages.success(request, f"Mesa {cuenta.mesa.etiqueta} liberada.")
    return redirect('ventas:salon')


@login_required
def productos_ajax(request):
    """Búsqueda de productos igual a la del POS (nombre o código desde 1 letra), o por rubro.
    El precio sale de la lista de la sucursal de la mesa."""
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    mesa_id = request.GET.get('mesa')
    m = Mesa.objects.select_related('zona__salon__sucursal').filter(pk=mesa_id).first() if mesa_id else None
    suc = servicios.sucursal_de_mesa(m) if m else None
    term = request.GET.get('term', '').strip()
    cat = request.GET.get('categoria', '')
    if term:
        qs = Producto.objects.filter(Q(nombre__icontains=term) | Q(codigo_barra__exact=term))
    elif cat == 'sin':
        qs = Producto.objects.filter(activo=True, categoria__isnull=True)
    elif cat.isdigit():
        qs = Producto.objects.filter(activo=True, categoria_id=int(cat))
    else:
        return JsonResponse({'ok': True, 'productos': []})
    return JsonResponse({'ok': True, 'productos': [
        {'id': p.id, 'nombre': p.nombre, 'codigo': p.codigo_barra or '', 'stock': p.stock_actual,
         'precio': float(servicios.precio_producto(p, suc))}
        for p in qs.order_by('nombre')[:40]
    ]})


# =====================================================================
#  PRECUENTA (pide el mozo, imprime el cajero)
# =====================================================================

@login_required
@require_POST
def cuenta_pedir_precuenta(request, pk):
    r = _acceso_operar(request)
    if r:
        return r
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        messages.info(request, 'La cuenta ya no estaba abierta.')
        return redirect('ventas:salon')
    if not cuenta.items.exists():
        messages.error(request, 'La cuenta está vacía: no hay nada para cobrar.')
    elif cuenta.estado == Cuenta.ABIERTA:
        cuenta.estado = Cuenta.PRECUENTA
        cuenta.precuenta_pedida_en = timezone.now()
        cuenta.precuenta_pedida_por = request.user
        cuenta.precuenta_impresa_en = None
        cuenta.save(update_fields=['estado', 'precuenta_pedida_en', 'precuenta_pedida_por', 'precuenta_impresa_en'])
        # Sale sola en la impresora de ticket (sin pasos intermedios).
        res = _imprimir_precuenta(cuenta)
        if res == 'impresa':
            messages.success(request, 'Precuenta impresa. Ya podés llevarla a la mesa.')
        else:
            messages.warning(request, 'No hay una impresora de ticket conectada en el servidor: la precuenta quedó en la cola de '
                                      'impresión y sale en cuanto una PC con impresora la tome.')
    return redirect('salon:mesa', pk=cuenta.mesa_id)


def _imprimir_precuenta(cuenta):
    """Imprime la precuenta en la estación 'ticket' del gestor del servidor; si no se puede, la deja en la cola.
    Devuelve 'impresa' o 'encolada'."""
    texto = servicios.texto_precuenta(cuenta, EmpresaConfig.objects.first())
    if servicios.imprimir_en_servidor(texto, 'ticket'):
        cuenta.precuenta_impresa_en = timezone.now()
        cuenta.save(update_fields=['precuenta_impresa_en'])
        return 'impresa'
    TrabajoImpresion.objects.create(cuenta=cuenta, estacion='ticket', contenido=texto)
    return 'encolada'


@login_required
@require_POST
def cuenta_precuenta_reimprimir(request, pk):
    """Vuelve a sacar la precuenta (cualquiera que opere el salón): impresora del servidor o, si no hay, cola."""
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        return JsonResponse({'ok': False, 'error': 'La cuenta ya no está abierta.'}, status=404)
    if cuenta.estado != Cuenta.PRECUENTA:
        return JsonResponse({'ok': False, 'error': 'Primero hay que pedir la precuenta.'}, status=400)
    return JsonResponse({'ok': True, 'resultado': _imprimir_precuenta(cuenta)})


@login_required
@require_POST
def cuenta_reabrir(request, pk):
    """El mozo se arrepiente: la mesa vuelve a 'abierta' (pueden seguir pidiendo)."""
    r = _acceso_operar(request)
    if r:
        return r
    cuenta = _cuenta_abierta(pk)
    if cuenta and servicios.cuenta_bloqueada_para(request.user, cuenta):
        messages.error(request, 'La precuenta ya se imprimió. Solo el cajero puede cancelarla.')
        return redirect('salon:mesa', pk=cuenta.mesa_id)
    if cuenta and cuenta.estado == Cuenta.PRECUENTA:
        cuenta.estado = Cuenta.ABIERTA
        cuenta.precuenta_impresa_en = None
        cuenta.save(update_fields=['estado', 'precuenta_impresa_en'])
        messages.info(request, 'Se canceló el pedido de precuenta.')
    return redirect('salon:mesa', pk=cuenta.mesa_id) if cuenta else redirect('ventas:salon')


@login_required
def cuenta_precuenta_texto(request, pk):
    """Texto del ticket de precuenta, para mandarlo a la impresora local del cajero."""
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    if not servicios.puede_cobrar(request.user):
        return JsonResponse({'ok': False, 'error': 'Solo el cajero imprime la precuenta.'}, status=403)
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        return JsonResponse({'ok': False, 'error': 'La cuenta ya no está abierta.'}, status=404)
    return JsonResponse({'ok': True, 'texto': servicios.texto_precuenta(cuenta, EmpresaConfig.objects.first())})


@login_required
def cuenta_precuenta_pantalla(request, pk):
    """Plan B de impresión: la precuenta como página para imprimir desde el navegador."""
    r = _acceso_operar(request)
    if r:
        return r
    if not servicios.puede_cobrar(request.user):
        messages.error(request, 'Solo el cajero imprime la precuenta.')
        return redirect('ventas:salon')
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        return redirect('ventas:salon')
    return render(request, 'salon/precuenta_pantalla.html', {
        'cuenta': cuenta, 'texto': servicios.texto_precuenta(cuenta, EmpresaConfig.objects.first()),
    })


@login_required
@require_POST
def cuenta_precuenta_servidor(request, pk):
    """Imprime la precuenta por el gestor de impresión del servidor (si lo hay ahí)."""
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    if not servicios.puede_cobrar(request.user):
        return JsonResponse({'ok': False, 'error': 'Solo el cajero imprime la precuenta.'}, status=403)
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        return JsonResponse({'ok': False, 'error': 'La cuenta ya no está abierta.'}, status=404)
    ok = servicios.imprimir_en_servidor(servicios.texto_precuenta(cuenta, EmpresaConfig.objects.first()), 'ticket')
    return JsonResponse({'ok': True, 'impresa': ok})


@login_required
@require_POST
def cuenta_precuenta_impresa(request, pk):
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    if not servicios.puede_cobrar(request.user):
        return JsonResponse({'ok': False, 'error': 'Solo el cajero imprime la precuenta.'}, status=403)
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        return JsonResponse({'ok': False, 'error': 'La cuenta ya no está abierta.'}, status=404)
    if cuenta.estado == Cuenta.ABIERTA:  # el cajero la imprime por su cuenta: queda en precuenta igual
        cuenta.estado = Cuenta.PRECUENTA
        cuenta.precuenta_pedida_en = cuenta.precuenta_pedida_en or timezone.now()
        cuenta.precuenta_pedida_por = cuenta.precuenta_pedida_por or request.user
    cuenta.precuenta_impresa_en = timezone.now()
    cuenta.save(update_fields=['estado', 'precuenta_pedida_en', 'precuenta_pedida_por', 'precuenta_impresa_en'])
    registrar_log(request, 'UPDATE', f"Precuenta impresa: {cuenta.mesa.etiqueta}", modelo='Cuenta', objeto_id=cuenta.pk)
    return JsonResponse({'ok': True})


# =====================================================================
#  COCINA: comandas por estación y cola de impresión
# =====================================================================

@login_required
@require_POST
def cuenta_enviar_cocina(request, pk):
    """Manda a cocina/barra lo que todavía no salió. Cada estación recibe solo lo suyo."""
    r = _acceso_operar(request, ajax=True)
    if r:
        return r
    cuenta = _cuenta_abierta(pk)
    if not cuenta:
        return JsonResponse({'ok': False, 'error': 'La cuenta ya no está abierta.'}, status=404)
    ahora = timezone.now()
    with transaction.atomic():
        nuevos = list(cuenta.items.select_for_update(of=('self',)).select_related('producto__categoria').filter(enviado_cocina_en__isnull=True))
        if not nuevos:
            return JsonResponse({'ok': False, 'error': 'No hay pedidos nuevos para enviar.'}, status=400)
        grupos, creados = {}, []
        for it in nuevos:
            est = servicios.estacion_de_producto(it.producto)
            if est:
                grupos.setdefault(est, []).append(it)
        for est, items in grupos.items():
            creados.append(TrabajoImpresion.objects.create(
                cuenta=cuenta, estacion=est, contenido=servicios.texto_comanda(cuenta, items, est, timezone.localtime(ahora)),
            ))
        ItemCuenta.objects.filter(pk__in=[i.pk for i in nuevos]).update(enviado_cocina_en=ahora)
    # Si el gestor de impresión está instalado en el servidor, sale directo; si no, queda en la cola
    # y la imprime la PC que tenga la impresora (pantalla "Impresión de comandas").
    directas = 0
    for t in creados:
        if servicios.imprimir_en_servidor(t.contenido, t.estacion):
            TrabajoImpresion.objects.filter(pk=t.pk).update(impreso_en=timezone.now())
            directas += 1
    d = servicios.serializar_cuenta(cuenta)
    return JsonResponse({'ok': True, 'cuenta': d, 'comandas': len(grupos), 'impresas_en_servidor': directas})


@login_required
def estacion_impresion(request):
    """Pantalla para dejar abierta en la PC que tiene la impresora (cocina, barra o caja)."""
    if not _modulo_activo():
        return redirect('core:dashboard')
    from apps.configuracion.models import Impresora
    return render(request, 'salon/estacion_impresion.html', {
        'estaciones': Impresora.objects.filter(activa=True).order_by('nombre'),
    })


@login_required
def cola_pendientes(request):
    """Entrega las comandas pendientes de las estaciones pedidas y las 'reclama' 30 s (evita doble impresión)."""
    if not _modulo_activo():
        return JsonResponse({'ok': False, 'trabajos': []}, status=403)
    estaciones = [e for e in request.GET.get('estaciones', '').split(',') if e]
    if not estaciones:
        return JsonResponse({'ok': True, 'trabajos': []})
    ahora = timezone.now()
    limite = ahora - timedelta(seconds=30)
    with transaction.atomic():
        pend = list(TrabajoImpresion.objects.select_for_update().filter(
            impreso_en__isnull=True, estacion__in=estaciones,
        ).filter(Q(reclamado_en__isnull=True) | Q(reclamado_en__lt=limite))[:20])
        TrabajoImpresion.objects.filter(pk__in=[t.pk for t in pend]).update(reclamado_en=ahora)
    return JsonResponse({'ok': True, 'trabajos': [
        {'id': t.id, 'estacion': t.estacion, 'contenido': t.contenido} for t in pend
    ]})


@login_required
@require_POST
def cola_marcar(request, pk):
    ahora = timezone.now()
    t = TrabajoImpresion.objects.select_related('cuenta').filter(pk=pk, impreso_en__isnull=True).first()
    if t:
        TrabajoImpresion.objects.filter(pk=t.pk).update(impreso_en=ahora)
        c = t.cuenta
        if t.estacion == 'ticket' and c and c.estado == Cuenta.PRECUENTA and not c.precuenta_impresa_en:
            Cuenta.objects.filter(pk=c.pk).update(precuenta_impresa_en=ahora)   # la precuenta ya salió
    return JsonResponse({'ok': True})
