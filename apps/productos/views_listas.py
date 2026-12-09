"""Listas de precios (cartas): alta, edición, baja y carga de precios por producto."""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.configuracion.audit import registrar_log

from .forms_listas import ListaPrecioForm
from .models import ListaPrecio, PrecioProducto, Producto

CENTAVOS = Decimal('0.01')


def puede_gestionar_precios(user):
    return user.is_authenticated and (
        user.is_superuser
        or getattr(user, 'rol', '') in ('admin', 'gerente')
        or user.groups.filter(name='Administrador').exists()
    )


def _sin_permiso(request):
    messages.error(request, 'No tenés permisos para administrar listas de precios.')
    return redirect('core:dashboard')


@login_required
def lista_listas_precio(request):
    if not puede_gestionar_precios(request.user):
        return _sin_permiso(request)
    listas = ListaPrecio.objects.annotate(
        cant_precios=Count('precios_productos', distinct=True),
    ).prefetch_related('sucursales')
    total_productos = Producto.objects.filter(activo=True).count()
    return render(request, 'productos/lista_listas_precio.html', {
        'listas': listas, 'total_productos': total_productos,
    })


def _guardar_lista(request, form, nuevo):
    with transaction.atomic():
        lista = form.save()
        if lista.es_default:
            ListaPrecio.objects.exclude(pk=lista.pk).update(es_default=False)
    registrar_log(
        request, 'CREATE' if nuevo else 'UPDATE',
        f"{'Alta' if nuevo else 'Modificación'} de lista de precios: {lista.nombre}",
        modelo='ListaPrecio', objeto_id=lista.pk,
    )
    return lista


@login_required
def crear_lista_precio(request):
    if not puede_gestionar_precios(request.user):
        return _sin_permiso(request)
    form = ListaPrecioForm(request.POST or None, initial={'activa': True})
    if request.method == 'POST' and form.is_valid():
        lista = _guardar_lista(request, form, True)
        messages.success(request, 'Lista creada. Ahora cargá sus precios.')
        return redirect('productos:precios_lista', pk=lista.pk)
    return render(request, 'productos/form_lista_precio.html', {'form': form, 'titulo': 'Nueva lista de precios'})


@login_required
def editar_lista_precio(request, pk):
    if not puede_gestionar_precios(request.user):
        return _sin_permiso(request)
    lista = get_object_or_404(ListaPrecio, pk=pk)
    form = ListaPrecioForm(request.POST or None, instance=lista)
    if request.method == 'POST' and form.is_valid():
        _guardar_lista(request, form, False)
        messages.success(request, 'Lista guardada.')
        return redirect('productos:lista_listas_precio')
    return render(request, 'productos/form_lista_precio.html', {'form': form, 'titulo': f'Editar lista: {lista.nombre}'})


@login_required
def eliminar_lista_precio(request, pk):
    if not puede_gestionar_precios(request.user):
        return _sin_permiso(request)
    lista = get_object_or_404(ListaPrecio, pk=pk)
    sucursales = list(lista.sucursales.values_list('nombre', flat=True))
    bloqueo = None
    if sucursales:
        bloqueo = ("Esta lista la usan estas sucursales: " + ", ".join(sucursales) +
                   ". Cambiales la lista en Configuración > Sucursales antes de eliminarla, "
                   "o desactivala si solo querés dejar de usarla.")
    elif lista.es_default:
        bloqueo = "Es la lista por defecto. Marcá otra como por defecto antes de eliminarla."
    cant = lista.precios_productos.count()
    if request.method == 'POST' and not bloqueo:
        nombre, lid = lista.nombre, lista.pk
        lista.delete()
        registrar_log(request, 'DELETE', f"Baja de lista de precios: {nombre} ({cant} precios)",
                      modelo='ListaPrecio', objeto_id=lid)
        messages.success(request, 'Lista eliminada.')
        return redirect('productos:lista_listas_precio')
    return render(request, 'productos/confirmar_borrado_lista.html', {
        'lista': lista, 'bloqueo': bloqueo, 'cant_precios': cant,
    })


def _decimal(texto):
    """Convierte '1.234,50' / '1234.5' / '1234,5' a Decimal con 2 decimales. None si vacío."""
    t = (texto or '').strip().replace('$', '').replace(' ', '')
    if not t:
        return None
    if ',' in t and '.' in t:
        t = t.replace('.', '').replace(',', '.')   # 1.234,50 -> 1234.50
    elif ',' in t:
        t = t.replace(',', '.')
    valor = Decimal(t)                              # puede lanzar InvalidOperation
    if valor < 0 or not valor.is_finite():
        raise InvalidOperation
    return valor.quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def _aplicar_ajuste(lista, pct, sobrescribir):
    """Carga precios para TODOS los productos activos: precio base ± pct %."""
    factor = Decimal('1') + (pct / Decimal('100'))
    existentes = {pp.producto_id: pp for pp in PrecioProducto.objects.filter(lista_precio=lista)}
    nuevos, a_actualizar = [], []
    for p in Producto.objects.filter(activo=True):
        precio = (p.precio_venta * factor).quantize(CENTAVOS, rounding=ROUND_HALF_UP)
        pp = existentes.get(p.pk)
        if pp is None:
            nuevos.append(PrecioProducto(producto=p, lista_precio=lista, precio=precio))
        elif sobrescribir:
            pp.precio = precio
            a_actualizar.append(pp)
    with transaction.atomic():
        PrecioProducto.objects.bulk_create(nuevos)
        PrecioProducto.objects.bulk_update(a_actualizar, ['precio'])
    return len(nuevos), len(a_actualizar)


@login_required
def precios_lista(request, pk):
    if not puede_gestionar_precios(request.user):
        return _sin_permiso(request)
    lista = get_object_or_404(ListaPrecio, pk=pk)

    if request.method == 'POST':
        volver = request.POST.get('volver', '')
        destino = f"{request.path}?{volver}" if volver else request.path

        if request.POST.get('accion') == 'ajuste':
            try:
                pct = Decimal((request.POST.get('porcentaje') or '').replace(',', '.'))
                if not (Decimal('-90') <= pct <= Decimal('1000')):
                    raise InvalidOperation
            except InvalidOperation:
                messages.error(request, 'El porcentaje no es válido (entre -90 y 1000).')
                return redirect(destino)
            creados, cambiados = _aplicar_ajuste(lista, pct, request.POST.get('sobrescribir') == 'on')
            registrar_log(request, 'UPDATE',
                          f"Ajuste de {pct}% sobre precio base en lista {lista.nombre}: {creados} nuevos, {cambiados} actualizados",
                          modelo='ListaPrecio', objeto_id=lista.pk)
            messages.success(request, f'Listo: {creados} precios nuevos y {cambiados} actualizados.')
            return redirect(destino)

        # Guardado de la página: precio_<id> = valor ('' => sin precio propio, usa el base)
        errores, guardados, quitados = [], 0, 0
        ids = [int(k[7:]) for k in request.POST if k.startswith('precio_') and k[7:].isdigit()]
        productos = {p.pk: p for p in Producto.objects.filter(pk__in=ids)}
        existentes = {pp.producto_id: pp for pp in PrecioProducto.objects.filter(lista_precio=lista, producto_id__in=ids)}
        with transaction.atomic():
            for pid in ids:
                prod = productos.get(pid)
                if not prod:
                    continue
                try:
                    valor = _decimal(request.POST.get(f'precio_{pid}'))
                except InvalidOperation:
                    errores.append(prod.nombre)
                    continue
                pp = existentes.get(pid)
                if valor is None:
                    if pp:
                        pp.delete()
                        quitados += 1
                elif pp is None:
                    PrecioProducto.objects.create(producto=prod, lista_precio=lista, precio=valor)
                    guardados += 1
                elif pp.precio != valor:
                    pp.precio = valor
                    pp.save()
                    guardados += 1
        if guardados or quitados:
            registrar_log(request, 'UPDATE',
                          f"Precios de lista {lista.nombre}: {guardados} guardados, {quitados} quitados",
                          modelo='ListaPrecio', objeto_id=lista.pk)
        if errores:
            messages.error(request, 'Precio inválido en: ' + ', '.join(errores[:5]) + ('…' if len(errores) > 5 else '') +
                           '. Ese producto no se modificó.')
        messages.success(request, f'{guardados} precios guardados, {quitados} quitados (vuelven al precio base).')
        return redirect(destino)

    q = request.GET.get('q', '').strip()
    solo_sin_precio = request.GET.get('sin_precio') == '1'
    productos = Producto.objects.filter(activo=True).select_related('categoria').order_by('nombre')
    if q:
        productos = productos.filter(Q(nombre__icontains=q) | Q(codigo_barra__icontains=q))
    if solo_sin_precio:
        productos = productos.exclude(precios_lista__lista_precio=lista)
    page = Paginator(productos, 50).get_page(request.GET.get('page'))
    precios = {pp.producto_id: pp.precio for pp in
               PrecioProducto.objects.filter(lista_precio=lista, producto__in=[p.pk for p in page])}
    filas = [{'p': p, 'precio': precios.get(p.pk)} for p in page]
    return render(request, 'productos/precios_lista.html', {
        'lista': lista, 'filas': filas, 'page': page, 'q': q, 'sin_precio': solo_sin_precio,
        'querystring': request.GET.urlencode(),
        'con_precio': lista.precios_productos.count(),
        'total': Producto.objects.filter(activo=True).count(),
    })
