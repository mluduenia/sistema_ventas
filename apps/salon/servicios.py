"""Reglas del salón que no dependen de la pantalla."""
from decimal import Decimal

from apps.productos.models import PrecioProducto

ROLES_OPERATIVOS = ('admin', 'gerente', 'supervisor', 'vendedor', 'mozo', 'cajero', 'preventista')


def puede_operar(user):
    """Abrir mesas y cargar pedidos: cualquier usuario operativo (mozos incluidos)."""
    return user.is_authenticated and (user.is_superuser or getattr(user, 'rol', '') in ROLES_OPERATIVOS)


def puede_cobrar(user):
    """Cobrar mesas: solo quien puede cobrar en el POS (cajero y jerárquicos)."""
    return user.is_authenticated and bool(getattr(user, 'puede_cobrar', False))


def cuenta_bloqueada_para(user, cuenta):
    """Una vez impresa la precuenta, quien no cobra (mozo) no puede quitar, bajar ni anular nada:
    el cliente ya tiene en mano ese total y lo que se cobra tiene que coincidir con él."""
    return bool(cuenta.precuenta_impresa_en) and not puede_cobrar(user)


def sucursal_de_mesa(mesa):
    return mesa.zona.salon.sucursal


def precio_producto(producto, sucursal):
    """Precio según la lista de la sucursal del salón; si no hay, el precio base del producto."""
    if sucursal and sucursal.lista_precio_id:
        pp = PrecioProducto.objects.filter(producto=producto, lista_precio_id=sucursal.lista_precio_id).first()
        if pp:
            return pp.precio
    return producto.precio_venta


def _num(d):
    return float(Decimal(d))


def serializar_cuenta(cuenta):
    items = list(cuenta.items.select_related('producto'))
    return {
        'id': cuenta.id,
        'mesa': cuenta.mesa.etiqueta,
        'estado': cuenta.estado,
        'precuenta_impresa': bool(cuenta.precuenta_impresa_en),
        'pendientes_cocina': sum(1 for i in items if not i.enviado_cocina_en),
        'comensales': cuenta.comensales,
        'total': _num(sum((i.subtotal for i in items), Decimal('0'))),
        'items': [{
            'id': i.id, 'producto': i.producto.nombre, 'cantidad': i.cantidad,
            'precio': _num(i.precio_unitario), 'subtotal': _num(i.subtotal),
            'nota': i.nota, 'enviado': bool(i.enviado_cocina_en),
        } for i in items],
    }


# ---------------- impresión ----------------

def _centrar(t, ancho):
    return str(t).center(ancho)


def _dos_cols(izq, der, ancho):
    izq, der = str(izq), str(der)
    esp = ancho - len(izq) - len(der)
    return izq + (' ' * esp if esp >= 1 else ' ') + der


def texto_precuenta(cuenta, config, ancho=48):
    """Ticket NO fiscal para mostrarle al cliente antes de pagar."""
    from django.utils import timezone
    c = lambda t: _centrar(t, ancho)  # noqa: E731
    linea = '-' * ancho
    nombre = (config.nombre_fantasia or config.razon_social or 'MI COMERCIO') if config else 'MI COMERCIO'
    out = [c(nombre.upper())]
    if config and config.cuit:
        out.append(c(f"CUIT: {config.cuit}"))
    if config and config.direccion:
        out.append(c(config.direccion))
    out += [linea, c('*** PRECUENTA ***'), c('(NO VALIDO COMO FACTURA)'), linea]
    out.append(f"Mesa: {cuenta.mesa.etiqueta}  ({cuenta.mesa.zona.salon.nombre})")
    out.append(f"Fecha: {timezone.localtime().strftime('%d/%m/%Y %H:%M')}")
    out.append(f"Comensales: {cuenta.comensales}")
    out += [linea, _dos_cols('Cant  Descripcion', 'Subtotal', ancho), linea]
    total = Decimal('0')
    for i in cuenta.items.select_related('producto'):
        total += i.subtotal
        out.append(_dos_cols(f"{i.cantidad}x {i.producto.nombre[:30]}", f"${i.subtotal:.2f}", ancho))
        if i.nota:
            out.append(f"     ({i.nota})")
    out += [linea, _dos_cols('TOTAL A PAGAR:', f"${total:.2f}", ancho), linea,
            c('*** NO VALIDO COMO FACTURA ***'), c('Este documento es solo informativo'),
            c('Solicite su factura al pagar'), linea, c('Gracias por su visita!'), '\n\n\n\n']
    return '\n'.join(out)


def estacion_de_producto(producto):
    """Impresora de la comanda: la elegida en el producto, si no la del rubro; sin rubro -> 'comanda'.
    None = no se imprime."""
    return producto.estacion_comanda()


TITULOS_ESTACION = {'comanda': 'COMANDA DE COCINA', 'bebidas': 'BARRA / BEBIDAS', 'postres': 'POSTRES'}


def texto_comanda(cuenta, items, estacion, hora, ancho=42):
    c = lambda t: _centrar(t, ancho)  # noqa: E731
    titulo = TITULOS_ESTACION.get(estacion, estacion.upper())
    out = [c(f"*** {titulo} ***"), '=' * ancho,
           f"MESA: {cuenta.mesa.etiqueta.upper()}   ({cuenta.mesa.zona.salon.nombre})",
           f"HORA: {hora.strftime('%H:%M')}   PERSONAS: {cuenta.comensales}", '=' * ancho,
           'CANT - PRODUCTO', '-' * ancho]
    for i in items:
        prod = i.producto.nombre.upper()
        out.append(f"{i.cantidad}x {prod[:30] + '...' if len(prod) > 30 else prod}")
        if i.nota:
            out.append(f"     >> {i.nota.upper()}")
    out += ['=' * ancho, '\n\n\n\n']
    return '\n'.join(out)


# ---------------- envío al gestor de impresión instalado en el servidor ----------------


def imprimir_en_servidor(contenido, tipo, timeout=2):
    """Intenta imprimir por el gestor de impresión que esté instalado en el mismo equipo que el servidor.

    Devuelve True si lo aceptó. Si no hay gestor ahí (o no responde) devuelve False y el trabajo
    queda en la cola para que lo tome la PC que sí lo tiene.
    """
    import requests
    from django.conf import settings
    try:
        r = requests.post(getattr(settings, 'PRINT_SERVICE_URL', 'http://127.0.0.1:8085/print'), json={'contenido': contenido, 'tipo': tipo, 'modo': 'texto', 'cortar': True}, timeout=timeout)
        return r.ok
    except requests.RequestException:
        return False


# ---------------- cobro de una cuenta (a través del POS) ----------------

def _cuenta_para_cobrar(cuenta_id, bloquear=False):
    from .models import Cuenta
    qs = Cuenta.objects.select_related('mesa__zona__salon')
    if bloquear:
        qs = qs.select_for_update(of=('self',))
    return qs.filter(pk=cuenta_id, estado__in=Cuenta.ACTIVAS).first()


def datos_para_cobro(user, cuenta_id):
    """Lo que necesita el POS para mostrar una cuenta: (dict, None) o (None, mensaje de error)."""
    if not puede_cobrar(user):
        return None, 'Solo el cajero puede cobrar una mesa.'
    cuenta = _cuenta_para_cobrar(cuenta_id)
    if not cuenta:
        return None, 'Esa cuenta ya no está abierta (se cobró o se anuló).'
    items = list(cuenta.items.select_related('producto'))
    if not items:
        return None, 'La cuenta está vacía: no hay nada para cobrar.'
    return {
        'id': cuenta.id, 'mesa': cuenta.mesa.etiqueta, 'salon': cuenta.mesa.zona.salon.nombre,
        'total': _num(sum((i.subtotal for i in items), Decimal('0'))),
        'items': [{'id': i.producto_id, 'nombre': i.producto.nombre + (f' ({i.nota})' if i.nota else ''),
                   'precio': _num(i.precio_unitario), 'cantidad': i.cantidad} for i in items],
    }, None


def preparar_cobro_cuenta(user, cuenta_id, total_esperado):
    """Para el POS al procesar: (cuenta, items, None) o (None, None, mensaje). Los precios salen de la cuenta, no del navegador."""
    if not puede_cobrar(user):
        return None, None, 'Solo el cajero puede cobrar una mesa.'
    try:
        cuenta = _cuenta_para_cobrar(int(cuenta_id), bloquear=True)
    except (TypeError, ValueError):
        cuenta = None
    if not cuenta:
        return None, None, 'Esa cuenta ya no está abierta (se cobró o se anuló).'
    items = list(cuenta.items.select_related('producto'))
    if not items:
        return None, None, 'La cuenta está vacía.'
    total = sum((i.subtotal for i in items), Decimal('0')).quantize(Decimal('0.01'))
    try:
        esperado = Decimal(str(total_esperado)).quantize(Decimal('0.01'))
    except Exception:
        esperado = None
    if esperado != total:
        return None, None, (f'La cuenta de {cuenta.mesa.etiqueta} cambió mientras la cobrabas '
                            f'(ahora es ${total}). Volvé a abrir el cobro desde el salón.')
    return cuenta, [
        {'id': i.producto_id, 'cantidad': i.cantidad, 'precio_salon': str(i.precio_unitario)} for i in items
    ], None


def cerrar_cuenta_cobrada(cuenta, venta):
    from django.utils import timezone
    from .models import Cuenta
    cuenta.estado = Cuenta.COBRADA
    cuenta.venta = venta
    cuenta.cerrada_en = timezone.now()
    cuenta.save(update_fields=['estado', 'venta', 'cerrada_en'])


# ---------------- plano del salón ----------------

def ancho_mesa(mesa):
    """Ancho de la mesa en el plano (en % del ancho del salón), según capacidad y forma."""
    base = 7 if mesa.capacidad <= 2 else 9 if mesa.capacidad <= 4 else 11 if mesa.capacidad <= 6 else 13
    return base * 1.5 if mesa.forma == 'RECTANGULAR' and mesa.capacidad > 4 else base


def posiciones_plano(mesas, columnas=7, paso_x=12.0, paso_y=18.0, inicio_x=9.0, inicio_y=13.0):
    """{mesa_id: (x, y)}. Las mesas ubicadas conservan su lugar; las nuevas se acomodan en una grilla libre."""
    pos, ocupadas = {}, []
    for m in mesas:
        if m.pos_x is not None and m.pos_y is not None:
            pos[m.id] = (m.pos_x, m.pos_y)
            ocupadas.append((m.pos_x, m.pos_y))
    celdas = ((inicio_x + (i % columnas) * paso_x, inicio_y + (i // columnas) * paso_y) for i in range(10000))
    for m in mesas:
        if m.id in pos:
            continue
        for cx, cy in celdas:
            if cy > 95:
                cx, cy = 50.0, 90.0   # el salón se llenó: se apilan abajo, se arreglan editando el plano
            if all(abs(cx - ox) >= 9 or abs(cy - oy) >= 13 for ox, oy in ocupadas) or cy >= 90:
                pos[m.id] = (round(cx, 2), round(cy, 2))
                ocupadas.append((cx, cy))
                break
    return pos


def acotar(valor, minimo=2.0, maximo=98.0):
    try:
        return max(minimo, min(maximo, float(valor)))
    except (TypeError, ValueError):
        return None
