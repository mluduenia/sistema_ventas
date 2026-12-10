from django.db import models


class Categoria(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True, null=True)
    
    # 🔽 NUEVO: Enrutamiento dinámico de impresión
    estacion_impresion = models.CharField(
        "Impresora de Comanda",
        max_length=50, # Aumentamos a 50 por si la clave es larga
        blank=True,
        null=True,
        help_text="Clave de la impresora a la que va este rubro (se elige del listado)."
    )

    class Meta:
        verbose_name = 'Categoría'
        verbose_name_plural = 'Categorías'

    def __str__(self):
        return self.nombre


class Proveedor(models.Model):
    nombre_o_razon_social = models.CharField(max_length=150)
    cuit = models.CharField(max_length=20, blank=True, null=True)
    telefono = models.CharField(max_length=50, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    direccion = models.CharField(max_length=200, blank=True, null=True)

    class Meta:
        verbose_name = 'Proveedor'
        verbose_name_plural = 'Proveedores'

    def __str__(self):
        return self.nombre_o_razon_social


class Producto(models.Model):
    # (la estación de impresión se resuelve en estacion_comanda())
    codigo_barra = models.CharField(max_length=50, unique=True, blank=True, null=True)
    nombre = models.CharField(max_length=150)
    categoria = models.ForeignKey(Categoria, on_delete=models.SET_NULL, null=True, blank=True)
    NO_IMPRIMIR = 'NINGUNA'
    estacion_impresion = models.CharField(
        "Impresora de comanda", max_length=50, blank=True, null=True,
        help_text="Vacío: usa la del rubro. 'NINGUNA': no imprime comanda. Otro valor: clave de la impresora.")
    proveedor = models.ForeignKey(Proveedor, on_delete=models.SET_NULL, null=True, blank=True)
    precio_costo = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    precio_venta = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    stock_actual = models.IntegerField(default=0)
    stock_minimo = models.IntegerField(default=5)
    activo = models.BooleanField(default=True)
    alicuota_iva = models.DecimalField(
        "Alícuota IVA (%)",
        max_digits=5,
        decimal_places=2,
        default=21.00,
        help_text='Alícuota de IVA aplicable. Ej: 21.00, 10.50, 0.00'
    )
    precio_incluye_iva = models.BooleanField(
        "Precio incluye IVA",
        default=True,
        help_text='Si está marcado, el precio de venta ya incluye IVA.'
    )
    
    # --- Control de Lotes y Vencimientos ---
    maneja_lotes = models.BooleanField(
        default=False, 
        help_text="Si está tildado, este producto requiere control de lotes y vencimientos."
    )
    maneja_vencimiento = models.BooleanField(
        default=False, 
        help_text="Si está tildado, los lotes de este producto tienen fecha de vencimiento."
    )
    METODO_SALIDA_CHOICES = (
        ('FIFO', 'FIFO (Primero en entrar, primero en salir)'),
        ('FEFO', 'FEFO (Primero en vencer, primero en salir)'),
    )
    metodo_salida = models.CharField(
        max_length=10, choices=METODO_SALIDA_CHOICES, default='FIFO',
        help_text="Criterio para descontar stock al vender."
    )

    class Meta:
        verbose_name = 'Producto'
        verbose_name_plural = 'Productos'

    def estacion_comanda(self):
        """A qué impresora va la comanda de este producto (None = no se imprime).
        Primero manda lo elegido en el producto; si no, el rubro; sin rubro va a 'comanda'."""
        if self.estacion_impresion == self.NO_IMPRIMIR:
            return None
        if self.estacion_impresion:
            return self.estacion_impresion
        if not self.categoria_id:
            return 'comanda'
        return self.categoria.estacion_impresion or None

    def __str__(self):
        return f"{self.nombre} ({self.codigo_barra})"


# =========================================================
# LOTES Y VENCIMIENTOS
# =========================================================

class Lote(models.Model):
    """Representa un lote físico de un producto que ingresó al depósito."""
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='lotes')
    codigo_lote = models.CharField(max_length=50, help_text="Ej: LOTE-2023-10")
    fecha_ingreso = models.DateTimeField(auto_now_add=True)
    fecha_vencimiento = models.DateField(null=True, blank=True, help_text="Solo si el producto maneja vencimiento.")
    costo_unitario = models.DecimalField(max_digits=12, decimal_places=2, default=0.00, help_text="Costo de este lote específico.")

    class Meta:
        verbose_name = 'Lote'
        verbose_name_plural = 'Lotes'
        ordering = ['fecha_vencimiento', 'fecha_ingreso']

    def __str__(self):
        return f"{self.producto.nombre} - Lote {self.codigo_lote}"


class StockLote(models.Model):
    """El libro mayor de stock, pero desglosado por lote y sucursal."""
    lote = models.ForeignKey(Lote, on_delete=models.CASCADE, related_name='stocks')
    sucursal = models.ForeignKey(
        'configuracion.Sucursal', on_delete=models.CASCADE, related_name='stocks_lote'
    )
    cantidad_disponible = models.IntegerField(default=0)

    class Meta:
        unique_together = ('lote', 'sucursal')
        verbose_name = 'Stock por Lote'
        verbose_name_plural = 'Stocks por Lote'

    def __str__(self):
        return f"{self.lote} - {self.sucursal.nombre}: {self.cantidad_disponible}"

class MovimientoStock(models.Model):
    TIPO_CHOICES = [
        ('ENTRADA', 'Entrada / Compra'),
        ('SALIDA', 'Salida / Venta'),
        ('AJUSTE', 'Ajuste de Inventario'),
    ]

    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='movimientos')
    lote = models.ForeignKey(
        Lote, on_delete=models.SET_NULL, null=True, blank=True, 
        related_name='movimientos', help_text="Lote asociado a este movimiento"
    )
    sucursal = models.ForeignKey(
        'configuracion.Sucursal',
        on_delete=models.PROTECT,
        related_name='movimientos_stock',
        verbose_name="Sucursal",
        null=True, blank=True,
        help_text="Sucursal donde se registra este movimiento"
    )
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES)
    cantidad = models.IntegerField()
    fecha = models.DateTimeField(auto_now_add=True)
    motivo = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        verbose_name = 'Movimiento de Stock'
        verbose_name_plural = 'Movimientos de Stock'

    def __str__(self):
        return f"{self.tipo} - {self.producto.nombre} ({self.cantidad})"


# =========================================================
# LISTAS DE PRECIOS
# =========================================================

class ListaPrecio(models.Model):
    """Lista de precios (Central, Premium, Mayorista, etc.)"""
    nombre = models.CharField("Nombre", max_length=100)
    descripcion = models.CharField("Descripción", max_length=255, blank=True, null=True)
    activa = models.BooleanField("Activa", default=True)
    es_default = models.BooleanField(
        "Lista por Defecto", default=False,
        help_text="Se usa si la sucursal no tiene lista asignada"
    )
    orden = models.IntegerField("Orden", default=0, help_text="Para ordenar en listados")
    fecha_alta = models.DateTimeField("Fecha de Alta", auto_now_add=True, null=True)

    class Meta:
        verbose_name = "Lista de Precios"
        verbose_name_plural = "Listas de Precios"
        ordering = ['orden', 'nombre']

    def __str__(self):
        return self.nombre


class PrecioProducto(models.Model):
    """Precio de un producto en una lista específica."""
    producto = models.ForeignKey(
        Producto, on_delete=models.CASCADE, related_name='precios_lista'
    )
    lista_precio = models.ForeignKey(
        ListaPrecio, on_delete=models.CASCADE, related_name='precios_productos'
    )
    precio = models.DecimalField("Precio", max_digits=12, decimal_places=2)
    fecha_actualizacion = models.DateTimeField("Última Actualización", auto_now=True)

    class Meta:
        unique_together = ('producto', 'lista_precio')
        verbose_name = "Precio de Producto"
        verbose_name_plural = "Precios de Productos"
        ordering = ['producto__nombre', 'lista_precio__nombre']

    def __str__(self):
        return f"{self.producto.nombre} - {self.lista_precio.nombre}: ${self.precio}"


# =========================================================
# STOCK POR SUCURSAL
# =========================================================

class StockSucursal(models.Model):
    """Stock de un producto en una sucursal específica."""
    producto = models.ForeignKey(
        Producto, on_delete=models.CASCADE, related_name='stocks_sucursal'
    )
    sucursal = models.ForeignKey(
        'configuracion.Sucursal', on_delete=models.CASCADE, related_name='stocks'
    )
    cantidad = models.IntegerField("Cantidad", default=0)
    stock_minimo = models.IntegerField("Stock Mínimo", default=5)
    fecha_actualizacion = models.DateTimeField("Última Actualización", auto_now=True)

    class Meta:
        unique_together = ('producto', 'sucursal')
        verbose_name = "Stock por Sucursal"
        verbose_name_plural = "Stocks por Sucursal"
        ordering = ['producto__nombre', 'sucursal__nombre']

    def __str__(self):
        return f"{self.producto.nombre} - {self.sucursal.nombre}: {self.cantidad}"

    @property
    def necesita_reposicion(self):
        return self.cantidad <= self.stock_minimo