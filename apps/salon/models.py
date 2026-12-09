from decimal import Decimal

from django.db import models


class Salon(models.Model):
    """Un ambiente físico del negocio: Salón Principal, Terraza, Patio..."""
    sucursal = models.ForeignKey(
        'configuracion.Sucursal', on_delete=models.PROTECT, related_name='salones',
        verbose_name="Sucursal", null=True, blank=True,
    )
    nombre = models.CharField("Nombre", max_length=80)
    orden = models.PositiveSmallIntegerField("Orden", default=0, help_text="Menor número se muestra primero.")
    activo = models.BooleanField("Activo", default=True)

    class Meta:
        verbose_name = "Salón"
        verbose_name_plural = "Salones"
        ordering = ['orden', 'nombre']
        constraints = [
            models.UniqueConstraint(fields=['sucursal', 'nombre'], name='salon_nombre_unico_por_sucursal'),
        ]

    def __str__(self):
        return f"{self.nombre} ({self.sucursal.nombre})" if self.sucursal_id else self.nombre


class Zona(models.Model):
    """Una sección dentro de un salón: Ventana, Barra, Zona 1..."""
    salon = models.ForeignKey(Salon, on_delete=models.PROTECT, related_name='zonas', verbose_name="Salón")
    nombre = models.CharField("Nombre", max_length=80)
    orden = models.PositiveSmallIntegerField("Orden", default=0)
    activa = models.BooleanField("Activa", default=True)

    class Meta:
        verbose_name = "Zona"
        verbose_name_plural = "Zonas"
        ordering = ['orden', 'nombre']
        constraints = [
            models.UniqueConstraint(fields=['salon', 'nombre'], name='zona_nombre_unico_por_salon'),
        ]

    def __str__(self):
        return f"{self.salon} / {self.nombre}"


class Mesa(models.Model):
    """Una mesa, dentro de una zona. El nombre no se repite dentro del mismo salón."""
    zona = models.ForeignKey(Zona, on_delete=models.PROTECT, related_name='mesas', verbose_name="Zona")
    nombre = models.CharField("Mesa", max_length=40, help_text="Ej: 1, 12, Barra 3")
    capacidad = models.PositiveSmallIntegerField("Capacidad (personas)", default=4)
    orden = models.PositiveSmallIntegerField("Orden", default=0)
    activa = models.BooleanField("Activa", default=True)
    FORMAS = [('CUADRADA', 'Cuadrada'), ('REDONDA', 'Redonda'), ('RECTANGULAR', 'Rectangular')]
    forma = models.CharField("Forma en el plano", max_length=12, choices=FORMAS, default='CUADRADA')
    # Posición en el plano del salón, en % del ancho (x) y del alto (y). Sin valor = todavía sin ubicar.
    pos_x = models.FloatField("Posición X (%)", null=True, blank=True)
    pos_y = models.FloatField("Posición Y (%)", null=True, blank=True)

    class Meta:
        verbose_name = "Mesa"
        verbose_name_plural = "Mesas"
        ordering = ['orden', 'nombre']

    @property
    def salon(self):
        return self.zona.salon

    @property
    def etiqueta(self):
        """'3' -> 'Mesa 3'; 'Mesa 3' o 'Barra 2' se muestran tal cual."""
        n = self.nombre.strip()
        return n if n.lower().startswith('mesa') or not n.isdigit() else f"Mesa {n}"

    def __str__(self):
        return f"{self.etiqueta} ({self.zona})"


class Cuenta(models.Model):
    """La cuenta abierta de una mesa: lo que pidieron y todavía no pagaron."""
    ABIERTA, PRECUENTA, COBRADA, ANULADA = 'ABIERTA', 'PRECUENTA', 'COBRADA', 'ANULADA'
    ESTADOS = [(ABIERTA, 'Abierta'), (PRECUENTA, 'Precuenta pedida'), (COBRADA, 'Cobrada'), (ANULADA, 'Anulada')]
    ACTIVAS = (ABIERTA, PRECUENTA)  # la mesa está ocupada mientras la cuenta está en alguno de estos estados

    mesa = models.ForeignKey(Mesa, on_delete=models.PROTECT, related_name='cuentas', verbose_name="Mesa")
    estado = models.CharField("Estado", max_length=10, choices=ESTADOS, default=ABIERTA)
    precuenta_pedida_en = models.DateTimeField("Precuenta pedida", null=True, blank=True)
    precuenta_pedida_por = models.ForeignKey(
        'usuarios.Usuario', on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
    )
    precuenta_impresa_en = models.DateTimeField("Precuenta impresa", null=True, blank=True)
    comensales = models.PositiveSmallIntegerField("Comensales", default=1)
    nota = models.CharField("Nota", max_length=200, blank=True)
    abierta_por = models.ForeignKey(
        'usuarios.Usuario', on_delete=models.PROTECT, related_name='cuentas_abiertas', verbose_name="Abierta por",
    )
    abierta_en = models.DateTimeField("Abierta", auto_now_add=True)
    cerrada_en = models.DateTimeField("Cerrada", null=True, blank=True)
    venta = models.ForeignKey(
        'ventas.Venta', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='cuentas_salon', verbose_name="Venta generada",
    )

    class Meta:
        verbose_name = "Cuenta de mesa"
        verbose_name_plural = "Cuentas de mesa"
        ordering = ['-abierta_en']
        constraints = [
            # una sola cuenta abierta por mesa
            models.UniqueConstraint(
                fields=['mesa'], condition=models.Q(estado__in=['ABIERTA', 'PRECUENTA']),
                name='una_cuenta_abierta_por_mesa',
            ),
        ]

    def __str__(self):
        return f"Cuenta #{self.pk} - {self.mesa.etiqueta}"

    @property
    def total(self):
        return sum((i.subtotal for i in self.items.all()), Decimal('0'))


class ItemCuenta(models.Model):
    cuenta = models.ForeignKey(Cuenta, on_delete=models.CASCADE, related_name='items')
    producto = models.ForeignKey('productos.Producto', on_delete=models.PROTECT, related_name='+')
    cantidad = models.PositiveSmallIntegerField("Cantidad", default=1)
    precio_unitario = models.DecimalField("Precio unitario", max_digits=12, decimal_places=2)
    nota = models.CharField("Aclaración", max_length=120, blank=True, help_text="Ej: sin cebolla, bien cocido")
    agregado_por = models.ForeignKey('usuarios.Usuario', on_delete=models.PROTECT, related_name='+')
    agregado_en = models.DateTimeField(auto_now_add=True)
    enviado_cocina_en = models.DateTimeField("Enviado a cocina", null=True, blank=True)

    class Meta:
        ordering = ['id']

    @property
    def subtotal(self):
        return self.precio_unitario * self.cantidad

    def __str__(self):
        return f"{self.cantidad} x {self.producto.nombre}"


class TrabajoImpresion(models.Model):
    """Comanda pendiente de imprimir. La toma la PC que tiene la impresora (ver 'Estación de impresión')."""
    cuenta = models.ForeignKey(Cuenta, on_delete=models.CASCADE, related_name='trabajos', null=True, blank=True)
    estacion = models.CharField("Estación", max_length=50)
    contenido = models.TextField("Texto a imprimir")
    creado_en = models.DateTimeField(auto_now_add=True)
    reclamado_en = models.DateTimeField(null=True, blank=True)
    impreso_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['id']
        verbose_name = "Trabajo de impresión"
        verbose_name_plural = "Trabajos de impresión"

    def __str__(self):
        return f"Comanda {self.estacion} #{self.pk}"
