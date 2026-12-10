from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.configuracion.models import Sucursal

from .models import ListaPrecio, PrecioProducto, Producto


class ListasPrecioTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='adm', password='x', email='a@a.com')
        self.vendedor = User.objects.create_user(username='ven', password='x', rol='vendedor')
        self.client.force_login(self.admin)
        self.p1 = Producto.objects.create(nombre='Milanesa', codigo_barra='111', precio_venta=Decimal('1000.00'))
        self.p2 = Producto.objects.create(nombre='Gaseosa', codigo_barra='222', precio_venta=Decimal('500.00'))
        self.p3 = Producto.objects.create(nombre='Viejo', codigo_barra='333', precio_venta=Decimal('100.00'), activo=False)

    def _lista(self, nombre='Terraza', **kw):
        return ListaPrecio.objects.create(nombre=nombre, **kw)

    def test_vendedor_no_entra(self):
        self.client.force_login(self.vendedor)
        r = self.client.get(reverse('productos:lista_listas_precio'))
        self.assertEqual(r.status_code, 302)
        r = self.client.post(reverse('productos:crear_lista_precio'), {'nombre': 'X', 'orden': 0})
        self.assertFalse(ListaPrecio.objects.exists())

    def test_crear_editar_listar(self):
        r = self.client.post(reverse('productos:crear_lista_precio'), {'nombre': 'Terraza', 'orden': 1, 'activa': 'on'})
        lista = ListaPrecio.objects.get()
        self.assertRedirects(r, reverse('productos:precios_lista', args=[lista.pk]), fetch_redirect_response=False)
        self.client.post(reverse('productos:editar_lista_precio', args=[lista.pk]),
                         {'nombre': 'Terraza VIP', 'orden': 1, 'activa': 'on'})
        lista.refresh_from_db()
        self.assertEqual(lista.nombre, 'Terraza VIP')
        r = self.client.get(reverse('productos:lista_listas_precio'))
        self.assertContains(r, 'Terraza VIP')

    def test_nombre_unico(self):
        self._lista('Terraza')
        r = self.client.post(reverse('productos:crear_lista_precio'), {'nombre': 'terraza', 'orden': 0, 'activa': 'on'})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(ListaPrecio.objects.count(), 1)

    def test_una_sola_por_defecto(self):
        a = self._lista('A', es_default=True)
        self.client.post(reverse('productos:crear_lista_precio'),
                         {'nombre': 'B', 'orden': 0, 'activa': 'on', 'es_default': 'on'})
        a.refresh_from_db()
        self.assertFalse(a.es_default)
        self.assertEqual(ListaPrecio.objects.filter(es_default=True).count(), 1)

    def test_default_no_puede_estar_inactiva(self):
        r = self.client.post(reverse('productos:crear_lista_precio'), {'nombre': 'B', 'orden': 0, 'es_default': 'on'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(ListaPrecio.objects.exists())

    def test_guardar_precios_upsert_y_quitar(self):
        lista = self._lista()
        url = reverse('productos:precios_lista', args=[lista.pk])
        self.client.post(url, {f'precio_{self.p1.pk}': '1.200,50', f'precio_{self.p2.pk}': '600'})
        self.assertEqual(PrecioProducto.objects.get(producto=self.p1, lista_precio=lista).precio, Decimal('1200.50'))
        self.assertEqual(PrecioProducto.objects.get(producto=self.p2, lista_precio=lista).precio, Decimal('600.00'))
        # editar uno y vaciar el otro (vuelve al base)
        self.client.post(url, {f'precio_{self.p1.pk}': '1300', f'precio_{self.p2.pk}': ''})
        self.assertEqual(PrecioProducto.objects.get(producto=self.p1, lista_precio=lista).precio, Decimal('1300.00'))
        self.assertFalse(PrecioProducto.objects.filter(producto=self.p2, lista_precio=lista).exists())

    def test_precio_invalido_no_modifica(self):
        lista = self._lista()
        PrecioProducto.objects.create(producto=self.p1, lista_precio=lista, precio=Decimal('900'))
        url = reverse('productos:precios_lista', args=[lista.pk])
        self.client.post(url, {f'precio_{self.p1.pk}': 'abc', f'precio_{self.p2.pk}': '-5'})
        self.assertEqual(PrecioProducto.objects.get(producto=self.p1, lista_precio=lista).precio, Decimal('900.00'))
        self.assertFalse(PrecioProducto.objects.filter(producto=self.p2).exists())

    def test_ajuste_masivo(self):
        lista = self._lista()
        PrecioProducto.objects.create(producto=self.p1, lista_precio=lista, precio=Decimal('1111.00'))
        url = reverse('productos:precios_lista', args=[lista.pk])
        # sin pisar: solo carga los que faltan; los inactivos no se tocan
        self.client.post(url, {'accion': 'ajuste', 'porcentaje': '10'})
        self.assertEqual(PrecioProducto.objects.get(producto=self.p1, lista_precio=lista).precio, Decimal('1111.00'))
        self.assertEqual(PrecioProducto.objects.get(producto=self.p2, lista_precio=lista).precio, Decimal('550.00'))
        self.assertFalse(PrecioProducto.objects.filter(producto=self.p3).exists())
        # pisando
        self.client.post(url, {'accion': 'ajuste', 'porcentaje': '-10', 'sobrescribir': 'on'})
        self.assertEqual(PrecioProducto.objects.get(producto=self.p1, lista_precio=lista).precio, Decimal('900.00'))
        self.assertEqual(PrecioProducto.objects.get(producto=self.p2, lista_precio=lista).precio, Decimal('450.00'))

    def test_ajuste_porcentaje_invalido(self):
        lista = self._lista()
        url = reverse('productos:precios_lista', args=[lista.pk])
        self.client.post(url, {'accion': 'ajuste', 'porcentaje': '5000'})
        self.client.post(url, {'accion': 'ajuste', 'porcentaje': 'x'})
        self.assertFalse(PrecioProducto.objects.exists())

    def test_pantalla_precios_y_filtros(self):
        lista = self._lista()
        PrecioProducto.objects.create(producto=self.p1, lista_precio=lista, precio=Decimal('1234.50'))
        url = reverse('productos:precios_lista', args=[lista.pk])
        r = self.client.get(url)
        self.assertContains(r, 'Milanesa')
        self.assertContains(r, 'value="1234.50"')   # punto decimal en el input aunque el idioma sea es-ar
        self.assertNotContains(r, 'Viejo')           # inactivos no aparecen
        r = self.client.get(url, {'q': 'gaseosa'})
        self.assertNotContains(r, 'Milanesa')
        r = self.client.get(url, {'sin_precio': '1'})
        self.assertNotContains(r, 'Milanesa')
        self.assertContains(r, 'Gaseosa')

    def test_no_se_borra_si_la_usa_una_sucursal(self):
        lista = self._lista()
        Sucursal.objects.create(nombre='Centro', lista_precio=lista)
        self.client.post(reverse('productos:eliminar_lista_precio', args=[lista.pk]))
        self.assertTrue(ListaPrecio.objects.filter(pk=lista.pk).exists())

    def test_no_se_borra_la_default(self):
        lista = self._lista(es_default=True)
        self.client.post(reverse('productos:eliminar_lista_precio', args=[lista.pk]))
        self.assertTrue(ListaPrecio.objects.filter(pk=lista.pk).exists())

    def test_borrar_lista_borra_sus_precios(self):
        lista = self._lista()
        PrecioProducto.objects.create(producto=self.p1, lista_precio=lista, precio=Decimal('1'))
        self.client.post(reverse('productos:eliminar_lista_precio', args=[lista.pk]))
        self.assertFalse(ListaPrecio.objects.exists())
        self.assertFalse(PrecioProducto.objects.exists())
        self.assertTrue(Producto.objects.filter(pk=self.p1.pk).exists())


class ProductoEstacionFormTests(TestCase):
    def test_opciones_y_guardado(self):
        from apps.configuracion.models import Impresora
        from .forms import ProductoForm
        Impresora.objects.create(nombre='Barra', clave_estacion='barra', activa=True)
        f = ProductoForm()
        claves = [c[0] for c in f.fields['estacion_impresion'].choices]
        self.assertEqual(claves[:2], ['', 'NINGUNA'])
        self.assertIn('barra', claves)
        p = Producto.objects.create(nombre='Soda', precio_venta=1, estacion_impresion='barra')
        self.assertIn('barra', [c[0] for c in ProductoForm(instance=p).fields['estacion_impresion'].choices])
        self.assertIsNone(ProductoForm().fields['estacion_impresion'].clean('') or None)
