from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.configuracion.models import EmpresaConfig, Sucursal

from .models import Mesa, Salon, Zona


class SalonBase(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='adm', password='x', email='a@a.com')
        self.cajero = User.objects.create_user(username='caj', password='x', rol='cajero')
        self.config = EmpresaConfig.objects.first() or EmpresaConfig.objects.create()
        self.config.modulo_salon = True
        self.config.save()
        self.suc = Sucursal.objects.create(nombre='Central', tipo='CENTRAL', es_central=True)
        self.client.force_login(self.admin)


class PermisosTests(SalonBase):
    def test_modulo_apagado_redirige(self):
        self.config.modulo_salon = False
        self.config.save()
        r = self.client.get(reverse('salon:administrar'))
        self.assertRedirects(r, reverse('core:dashboard'), fetch_redirect_response=False)

    def test_cajero_no_administra(self):
        self.client.force_login(self.cajero)
        r = self.client.get(reverse('salon:administrar'))
        self.assertRedirects(r, reverse('core:dashboard'), fetch_redirect_response=False)
        r = self.client.post(reverse('salon:crear_salon'), {'sucursal': self.suc.pk, 'nombre': 'X', 'orden': 0, 'activo': 'on'})
        self.assertFalse(Salon.objects.exists())


class CrudTests(SalonBase):
    def _salon(self, nombre='Principal'):
        return Salon.objects.create(nombre=nombre, sucursal=self.suc)

    def test_crud_salon(self):
        r = self.client.post(reverse('salon:crear_salon'), {'sucursal': self.suc.pk, 'nombre': 'Principal', 'orden': 1, 'activo': 'on'})
        self.assertEqual(r.status_code, 302)
        s = Salon.objects.get()
        self.client.post(reverse('salon:editar_salon', args=[s.pk]), {'sucursal': self.suc.pk, 'nombre': 'Terraza', 'orden': 2})
        s.refresh_from_db()
        self.assertEqual(s.nombre, 'Terraza')
        self.assertFalse(s.activo)
        self.client.post(reverse('salon:eliminar_salon', args=[s.pk]))
        self.assertFalse(Salon.objects.exists())

    def test_salon_nombre_unico(self):
        self._salon('Principal')
        r = self.client.post(reverse('salon:crear_salon'), {'sucursal': self.suc.pk, 'nombre': 'principal', 'orden': 0})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Salon.objects.count(), 1)

    def test_crud_zona_y_unicidad(self):
        s = self._salon()
        self.client.post(reverse('salon:crear_zona', args=[s.pk]), {'nombre': 'Ventana', 'orden': 0, 'activa': 'on'})
        z = Zona.objects.get()
        self.assertEqual(z.salon, s)
        r = self.client.post(reverse('salon:crear_zona', args=[s.pk]), {'nombre': 'ventana', 'orden': 0})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Zona.objects.count(), 1)
        # el mismo nombre en otro salón sí se permite
        s2 = self._salon('Terraza')
        self.client.post(reverse('salon:crear_zona', args=[s2.pk]), {'nombre': 'Ventana', 'orden': 0})
        self.assertEqual(Zona.objects.count(), 2)

    def test_crud_mesa_y_nombre_unico_por_salon(self):
        s = self._salon()
        z1 = Zona.objects.create(salon=s, nombre='A')
        z2 = Zona.objects.create(salon=s, nombre='B')
        self.client.post(reverse('salon:crear_mesa', args=[z1.pk]),
                         {'zona': z1.pk, 'nombre': '1', 'capacidad': 4, 'orden': 0, 'activa': 'on'})
        m = Mesa.objects.get()
        # mismo nombre en otra zona del mismo salón: rechazado
        r = self.client.post(reverse('salon:crear_mesa', args=[z2.pk]),
                             {'zona': z2.pk, 'nombre': '1', 'capacidad': 2, 'orden': 0})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Mesa.objects.count(), 1)
        # mover la mesa a otra zona del mismo salón
        self.client.post(reverse('salon:editar_mesa', args=[m.pk]),
                         {'zona': z2.pk, 'nombre': '1', 'capacidad': 6, 'orden': 0, 'activa': 'on'})
        m.refresh_from_db()
        self.assertEqual((m.zona, m.capacidad), (z2, 6))
        # no se puede mover a una zona de otro salón
        otro = Zona.objects.create(salon=self._salon('Otro'), nombre='Z')
        r = self.client.post(reverse('salon:editar_mesa', args=[m.pk]),
                             {'zona': otro.pk, 'nombre': '1', 'capacidad': 6, 'orden': 0})
        self.assertEqual(r.status_code, 200)
        m.refresh_from_db()
        self.assertEqual(m.zona, z2)
        self.client.post(reverse('salon:eliminar_mesa', args=[m.pk]))
        self.assertFalse(Mesa.objects.exists())

    def test_mesa_capacidad_minima(self):
        z = Zona.objects.create(salon=self._salon(), nombre='A')
        r = self.client.post(reverse('salon:crear_mesa', args=[z.pk]),
                             {'zona': z.pk, 'nombre': '1', 'capacidad': 0, 'orden': 0})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Mesa.objects.exists())

    def test_no_se_borra_con_hijos(self):
        s = self._salon()
        z = Zona.objects.create(salon=s, nombre='A')
        Mesa.objects.create(zona=z, nombre='1')
        self.client.post(reverse('salon:eliminar_salon', args=[s.pk]))
        self.assertTrue(Salon.objects.filter(pk=s.pk).exists())
        self.client.post(reverse('salon:eliminar_zona', args=[z.pk]))
        self.assertTrue(Zona.objects.filter(pk=z.pk).exists())

    def test_pantalla_administrar_muestra_todo_y_orden_natural(self):
        s = self._salon()
        z = Zona.objects.create(salon=s, nombre='A')
        for n in ('10', '2', '1'):
            Mesa.objects.create(zona=z, nombre=n)
        r = self.client.get(reverse('salon:administrar'))
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        self.assertLess(html.index('Mesa 1<'), html.index('Mesa 2<'))
        self.assertLess(html.index('Mesa 2<'), html.index('Mesa 10<'))

    def test_pantalla_vacia(self):
        r = self.client.get(reverse('salon:administrar'))
        self.assertContains(r, 'Crear el primer salón')


class SucursalTests(SalonBase):
    def test_sucursal_obligatoria(self):
        r = self.client.post(reverse('salon:crear_salon'), {'nombre': 'Sin suc', 'orden': 0})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Salon.objects.exists())

    def test_mismo_nombre_en_distinta_sucursal_ok(self):
        otra = Sucursal.objects.create(nombre='Norte')
        Salon.objects.create(nombre='Principal', sucursal=self.suc)
        self.client.post(reverse('salon:crear_salon'), {'sucursal': otra.pk, 'nombre': 'Principal', 'orden': 0})
        self.assertEqual(Salon.objects.count(), 2)
        self.client.post(reverse('salon:crear_salon'), {'sucursal': otra.pk, 'nombre': 'principal', 'orden': 0})
        self.assertEqual(Salon.objects.count(), 2)

    def test_listado_muestra_sucursal_y_filtra(self):
        otra = Sucursal.objects.create(nombre='Norte')
        Salon.objects.create(nombre='A', sucursal=self.suc)
        Salon.objects.create(nombre='B', sucursal=otra)
        r = self.client.get(reverse('salon:administrar'))
        self.assertContains(r, 'Central')
        self.assertContains(r, 'Norte')
        r = self.client.get(reverse('salon:administrar') + f'?sucursal={otra.pk}')
        self.assertEqual([i['salon'].nombre for i in r.context['salones']], ['B'])

    def test_etiqueta_mesa_no_duplica(self):
        s = Salon.objects.create(nombre='A', sucursal=self.suc)
        z = Zona.objects.create(salon=s, nombre='Z')
        self.assertEqual(Mesa(zona=z, nombre='3').etiqueta, 'Mesa 3')
        self.assertEqual(Mesa(zona=z, nombre='Mesa 2').etiqueta, 'Mesa 2')
        self.assertEqual(Mesa(zona=z, nombre='Barra 1').etiqueta, 'Barra 1')

    def test_pantalla_salon_sin_boton_de_administrar(self):
        r = self.client.get(reverse('ventas:salon'))
        self.assertNotContains(r, 'Administrar salones')
        self.assertContains(r, 'Salones y Mesas')  # en el menú de Administración


# ---------------------------------------------------------------------
#  Operación: plano, apertura de mesa, cuenta
# ---------------------------------------------------------------------
import json
from decimal import Decimal

from apps.productos.models import Categoria, ListaPrecio, PrecioProducto, Producto

from .models import Cuenta, ItemCuenta


class OperacionBase(SalonBase):
    def setUp(self):
        super().setUp()
        User = get_user_model()
        self.mozo = User.objects.create_user(username='mozo', password='x', rol='mozo')
        self.cajero_u = User.objects.create_user(username='cajero2', password='x', rol='cajero')
        self.salon = Salon.objects.create(nombre='Principal', sucursal=self.suc)
        self.zona = Zona.objects.create(salon=self.salon, nombre='Ventana')
        self.mesa = Mesa.objects.create(zona=self.zona, nombre='1', capacidad=4)
        self.cat = Categoria.objects.create(nombre='Bebidas')
        self.cerveza = Producto.objects.create(nombre='Cerveza', categoria=self.cat, precio_venta=Decimal('1000.00'))

    def _post(self, url, data=None):
        return self.client.post(url, json.dumps(data or {}), content_type='application/json')

    def _abrir(self, user=None):
        if user:
            self.client.force_login(user)
        self.client.post(reverse('salon:mesa', args=[self.mesa.pk]), {'comensales': 3})
        return Cuenta.objects.get(mesa=self.mesa, estado='ABIERTA')


class PlanoTests(OperacionBase):
    def test_plano_muestra_mesas_libres_y_ocupadas(self):
        Mesa.objects.create(zona=self.zona, nombre='2')
        self._abrir()
        r = self.client.get(reverse('ventas:salon'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Mesa 1')
        self.assertContains(r, 'Libre')
        self.assertEqual((r.context['total_mesas'], r.context['ocupadas']), (2, 1))

    def test_plano_filtra_por_sucursal(self):
        otra = Sucursal.objects.create(nombre='Norte')
        s2 = Salon.objects.create(nombre='Norte salon', sucursal=otra)
        Mesa.objects.create(zona=Zona.objects.create(salon=s2, nombre='Z'), nombre='9')
        r = self.client.get(reverse('ventas:salon') + f'?sucursal={otra.pk}')
        self.assertContains(r, 'Mesa 9')
        self.assertNotContains(r, 'Ventana')

    def test_repartidor_no_entra(self):
        rep = get_user_model().objects.create_user(username='rep', password='x', rol='repartidor')
        self.client.force_login(rep)
        r = self.client.get(reverse('salon:mesa', args=[self.mesa.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Cuenta.objects.exists())

    def test_modulo_apagado(self):
        self.config.modulo_salon = False
        self.config.save()
        r = self.client.get(reverse('salon:mesa', args=[self.mesa.pk]))
        self.assertEqual(r.status_code, 302)


class CuentaTests(OperacionBase):
    def test_cualquier_operativo_abre_mesa(self):
        c = self._abrir(self.mozo)
        self.assertEqual((c.comensales, c.abierta_por), (3, self.mozo))

    def test_no_se_abren_dos_cuentas_en_la_misma_mesa(self):
        self._abrir()
        self.client.post(reverse('salon:mesa', args=[self.mesa.pk]), {'comensales': 2})
        self.assertEqual(Cuenta.objects.filter(mesa=self.mesa).count(), 1)

    def test_agregar_suma_y_calcula_total(self):
        c = self._abrir()
        self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk})
        r = self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk, 'cantidad': 2})
        d = r.json()['cuenta']
        self.assertEqual(len(d['items']), 1)
        self.assertEqual((d['items'][0]['cantidad'], d['total']), (3, 3000.0))

    def test_precio_sale_de_la_lista_de_la_sucursal(self):
        lista = ListaPrecio.objects.create(nombre='Salon')
        PrecioProducto.objects.create(producto=self.cerveza, lista_precio=lista, precio=Decimal('1500.00'))
        self.suc.lista_precio = lista
        self.suc.save()
        c = self._abrir()
        d = self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk}).json()['cuenta']
        self.assertEqual(d['total'], 1500.0)

    def test_mas_menos_quitar_y_nota(self):
        c = self._abrir()
        d = self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk}).json()['cuenta']
        iid = d['items'][0]['id']
        url = reverse('salon:cuenta_item', args=[c.pk, iid])
        self.assertEqual(self._post(url, {'accion': 'mas'}).json()['cuenta']['items'][0]['cantidad'], 2)
        self.assertEqual(self._post(url, {'accion': 'menos'}).json()['cuenta']['items'][0]['cantidad'], 1)
        self.assertEqual(self._post(url, {'accion': 'nota', 'nota': 'bien fria'}).json()['cuenta']['items'][0]['nota'], 'bien fria')
        self.assertEqual(self._post(url, {'accion': 'quitar'}).json()['cuenta']['items'], [])

    def test_lo_enviado_a_cocina_solo_lo_quita_el_cajero(self):
        c = self._abrir()
        it = ItemCuenta.objects.create(cuenta=c, producto=self.cerveza, cantidad=1, precio_unitario=1000,
                                       agregado_por=self.admin, enviado_cocina_en=timezone.now())
        url = reverse('salon:cuenta_item', args=[c.pk, it.pk])
        self.client.force_login(self.mozo)
        self.assertEqual(self._post(url, {'accion': 'quitar'}).status_code, 403)
        self.assertTrue(ItemCuenta.objects.filter(pk=it.pk).exists())
        # sumar sobre lo enviado crea una linea nueva
        d = self._post(url, {'accion': 'mas'}).json()['cuenta']
        self.assertEqual(len(d['items']), 2)
        self.client.force_login(self.cajero_u)
        self.assertEqual(self._post(url, {'accion': 'quitar'}).status_code, 200)

    def test_anular_vacia_la_hace_cualquiera_con_items_solo_el_cajero(self):
        c = self._abrir(self.mozo)
        self.client.post(reverse('salon:cuenta_anular', args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, 'ANULADA')
        # con pedidos
        c2 = self._abrir(self.mozo)
        self._post(reverse('salon:cuenta_agregar', args=[c2.pk]), {'producto_id': self.cerveza.pk})
        self.client.post(reverse('salon:cuenta_anular', args=[c2.pk]))
        c2.refresh_from_db()
        self.assertEqual(c2.estado, 'ABIERTA')
        self.client.force_login(self.cajero_u)
        self.client.post(reverse('salon:cuenta_anular', args=[c2.pk]))
        c2.refresh_from_db()
        self.assertEqual(c2.estado, 'ANULADA')

    def test_pantalla_de_cuenta_y_productos(self):
        c = self._abrir()
        r = self.client.get(reverse('salon:mesa', args=[self.mesa.pk]))
        self.assertContains(r, 'Cuenta')
        r = self.client.get(reverse('salon:productos_ajax') + f'?mesa={self.mesa.pk}&categoria={self.cat.pk}')
        self.assertEqual([p['nombre'] for p in r.json()['productos']], ['Cerveza'])
        r = self.client.get(reverse('salon:productos_ajax') + f'?mesa={self.mesa.pk}&term=cerv')
        self.assertEqual(len(r.json()['productos']), 1)
        # tras anular, la mesa vuelve a estar libre
        self.client.post(reverse('salon:cuenta_anular', args=[c.pk]))
        self.assertContains(self.client.get(reverse('salon:mesa', args=[self.mesa.pk])), 'Abrir mesa')


# ---------------------------------------------------------------------
#  Precuenta y cocina
# ---------------------------------------------------------------------
from apps.configuracion.models import Impresora

from .models import TrabajoImpresion


class PrecuentaTests(OperacionBase):
    def _con_items(self, user=None):
        c = self._abrir(user)
        self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk, 'cantidad': 2})
        return c

    def test_mozo_pide_precuenta_y_mesa_sigue_ocupada(self):
        c = self._con_items(self.mozo)
        self.client.post(reverse('salon:cuenta_pedir_precuenta', args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, 'PRECUENTA')
        self.assertIsNotNone(c.precuenta_pedida_en)
        # la mesa no se puede abrir de nuevo
        self.client.post(reverse('salon:mesa', args=[self.mesa.pk]), {'comensales': 2})
        self.assertEqual(Cuenta.objects.filter(mesa=self.mesa).count(), 1)

    def test_no_se_pide_precuenta_de_cuenta_vacia(self):
        c = self._abrir()
        self.client.post(reverse('salon:cuenta_pedir_precuenta', args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, 'ABIERTA')

    def test_cajero_la_ve_en_el_plano_y_el_mozo_no(self):
        c = self._con_items()
        self.client.post(reverse('salon:cuenta_pedir_precuenta', args=[c.pk]))
        self.client.force_login(self.cajero_u)
        r = self.client.get(reverse('ventas:salon'))
        self.assertEqual(len(r.context['precuentas']), 1)
        self.assertContains(r, 'Precuentas para imprimir')
        self.client.force_login(self.mozo)
        self.assertEqual(self.client.get(reverse('ventas:salon')).context['precuentas'], [])

    def test_solo_el_cajero_imprime(self):
        c = self._con_items()
        self.client.post(reverse('salon:cuenta_pedir_precuenta', args=[c.pk]))
        self.client.force_login(self.mozo)
        self.assertEqual(self.client.get(reverse('salon:cuenta_precuenta_texto', args=[c.pk])).status_code, 403)
        self.assertEqual(self._post(reverse('salon:cuenta_precuenta_impresa', args=[c.pk])).status_code, 403)
        self.client.force_login(self.cajero_u)
        r = self.client.get(reverse('salon:cuenta_precuenta_texto', args=[c.pk]))
        self.assertIn('PRECUENTA', r.json()['texto'])
        self.assertIn('Mesa 1', r.json()['texto'])
        self.assertIn('$2000.00', r.json()['texto'])
        self._post(reverse('salon:cuenta_precuenta_impresa', args=[c.pk]))
        c.refresh_from_db()
        self.assertIsNotNone(c.precuenta_impresa_en)

    def test_si_cambia_la_cuenta_hay_que_reimprimir(self):
        c = self._con_items()
        self.client.post(reverse('salon:cuenta_pedir_precuenta', args=[c.pk]))
        self.client.force_login(self.cajero_u)
        self._post(reverse('salon:cuenta_precuenta_impresa', args=[c.pk]))
        self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk})
        c.refresh_from_db()
        self.assertIsNone(c.precuenta_impresa_en)
        self.assertEqual(c.estado, 'PRECUENTA')

    def test_reabrir(self):
        c = self._con_items()
        self.client.post(reverse('salon:cuenta_pedir_precuenta', args=[c.pk]))
        self.client.post(reverse('salon:cuenta_reabrir', args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, 'ABIERTA')

    def test_anular_cuenta_en_precuenta_libera_la_mesa(self):
        c = self._con_items()
        self.client.post(reverse('salon:cuenta_pedir_precuenta', args=[c.pk]))
        self.client.post(reverse('salon:cuenta_anular', args=[c.pk]))  # superuser puede cobrar
        c.refresh_from_db()
        self.assertEqual(c.estado, 'ANULADA')
        self.assertContains(self.client.get(reverse('salon:mesa', args=[self.mesa.pk])), 'Abrir mesa')


class CocinaTests(OperacionBase):
    def setUp(self):
        super().setUp()
        self.config.modulo_cocina = True
        self.config.save()
        self.cat_bar = self.cat
        self.cat_bar.estacion_impresion = 'bebidas'
        self.cat_bar.save()
        self.cat_coc = Categoria.objects.create(nombre='Minutas', estacion_impresion='comanda')
        self.milanesa = Producto.objects.create(nombre='Milanesa', categoria=self.cat_coc, precio_venta=5000)
        self.sin_cat = Producto.objects.create(nombre='Cubierto', precio_venta=100)
        self.nada = Categoria.objects.create(nombre='Varios', estacion_impresion='')
        self.no_imprime = Producto.objects.create(nombre='Propina', categoria=self.nada, precio_venta=1)

    def _agregar(self, c, *prods):
        for p in prods:
            self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': p.pk})

    def test_cada_estacion_recibe_lo_suyo(self):
        c = self._abrir()
        self._agregar(c, self.cerveza, self.milanesa, self.sin_cat, self.no_imprime)
        r = self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk]))
        self.assertEqual(r.json()['comandas'], 2)
        trabajos = {t.estacion: t.contenido for t in TrabajoImpresion.objects.all()}
        self.assertEqual(set(trabajos), {'bebidas', 'comanda'})
        self.assertIn('CERVEZA', trabajos['bebidas'])
        self.assertNotIn('MILANESA', trabajos['bebidas'])
        self.assertIn('MILANESA', trabajos['comanda'])
        self.assertIn('CUBIERTO', trabajos['comanda'])      # sin categoria -> comanda
        self.assertNotIn('PROPINA', trabajos['comanda'])    # estacion vacia -> no imprime
        self.assertIn('MESA 1', trabajos['comanda'])
        self.assertEqual(r.json()['cuenta']['pendientes_cocina'], 0)

    def test_solo_se_envia_lo_nuevo(self):
        c = self._abrir()
        self._agregar(c, self.cerveza)
        self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk]))
        self.assertEqual(self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk])).status_code, 400)
        self._agregar(c, self.cerveza)     # la linea ya enviada no se pisa: nueva linea
        d = self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk])).json()
        self.assertEqual(d['comandas'], 1)
        self.assertEqual(TrabajoImpresion.objects.count(), 2)
        self.assertEqual(len(d['cuenta']['items']), 2)

    def test_la_nota_sale_en_la_comanda(self):
        c = self._abrir()
        d = self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.milanesa.pk}).json()['cuenta']
        self._post(reverse('salon:cuenta_item', args=[c.pk, d['items'][0]['id']]), {'accion': 'nota', 'nota': 'sin sal'})
        self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk]))
        self.assertIn('SIN SAL', TrabajoImpresion.objects.get().contenido)

    def test_el_salon_comanda_aunque_el_modulo_cocina_este_apagado(self):
        self.config.modulo_cocina = False
        self.config.save()
        c = self._abrir()
        self._agregar(c, self.cerveza)
        self.assertTrue(self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk])).json()['ok'])
        html = self.client.get(reverse('salon:mesa', args=[self.mesa.pk])).content.decode()
        self.assertIn('Enviar a cocina', html)

    def test_impresora_elegida_en_el_producto_manda_sobre_el_rubro(self):
        self.cerveza.estacion_impresion = 'barra2'      # el rubro dice 'bebidas', el producto dice 'barra2'
        self.cerveza.save()
        gaseosa = Producto.objects.create(nombre='Gaseosa', categoria=self.cat_coc, precio_venta=900,
                                          estacion_impresion=Producto.NO_IMPRIMIR)   # no sale comanda
        c = self._abrir()
        self._agregar(c, self.cerveza, gaseosa, self.milanesa)
        r = self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk]))
        self.assertEqual(r.json()['comandas'], 2)
        self.assertEqual(sorted(TrabajoImpresion.objects.values_list('estacion', flat=True)), ['barra2', 'comanda'])
        self.assertFalse(c.items.filter(enviado_cocina_en__isnull=True).exists())   # la gaseosa queda como "enviada"

    def test_estacion_comanda_reglas(self):
        p = Producto.objects.create(nombre='X', categoria=self.cat_coc, precio_venta=1)
        self.assertEqual(p.estacion_comanda(), 'comanda')            # hereda del rubro
        p.estacion_impresion = 'barra'
        self.assertEqual(p.estacion_comanda(), 'barra')              # propio
        p.estacion_impresion = Producto.NO_IMPRIMIR
        self.assertIsNone(p.estacion_comanda())                      # no imprime
        self.assertEqual(Producto(nombre='Y').estacion_comanda(), 'comanda')   # sin rubro

    def test_cola_entrega_una_vez_y_se_marca(self):
        c = self._abrir()
        self._agregar(c, self.cerveza, self.milanesa)
        self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk]))
        r = self.client.get(reverse('salon:cola_pendientes') + '?estaciones=bebidas')
        self.assertEqual([t['estacion'] for t in r.json()['trabajos']], ['bebidas'])
        # otro puesto no recibe lo mismo mientras esta reclamado
        r2 = self.client.get(reverse('salon:cola_pendientes') + '?estaciones=bebidas')
        self.assertEqual(r2.json()['trabajos'], [])
        tid = r.json()['trabajos'][0]['id']
        self._post(reverse('salon:cola_marcar', args=[tid]))
        self.assertIsNotNone(TrabajoImpresion.objects.get(pk=tid).impreso_en)
        # si no se marca en 30 s, se vuelve a ofrecer
        t2 = TrabajoImpresion.objects.get(estacion='comanda')
        TrabajoImpresion.objects.filter(pk=t2.pk).update(reclamado_en=timezone.now() - timedelta(seconds=60))
        r3 = self.client.get(reverse('salon:cola_pendientes') + '?estaciones=comanda,bebidas')
        self.assertEqual([t['estacion'] for t in r3.json()['trabajos']], ['comanda'])

    def test_pantalla_estacion_lista_impresoras(self):
        Impresora.objects.create(nombre='Barra', clave_estacion='bebidas')
        r = self.client.get(reverse('salon:estacion_impresion'))
        self.assertContains(r, 'bebidas')


from unittest import mock


class ImpresionServidorTests(CocinaTests):
    def test_si_hay_gestor_en_el_servidor_sale_directo(self):
        c = self._abrir()
        self._agregar(c, self.cerveza, self.milanesa)
        with mock.patch('apps.salon.servicios.imprimir_en_servidor', return_value=True) as m:
            d = self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk])).json()
        self.assertEqual(d['impresas_en_servidor'], 2)
        self.assertEqual({call.args[1] for call in m.call_args_list}, {'bebidas', 'comanda'})
        self.assertFalse(TrabajoImpresion.objects.filter(impreso_en__isnull=True).exists())

    def test_si_no_hay_gestor_queda_en_la_cola(self):
        c = self._abrir()
        self._agregar(c, self.cerveza)
        with mock.patch('apps.salon.servicios.imprimir_en_servidor', return_value=False):
            d = self._post(reverse('salon:cuenta_enviar_cocina', args=[c.pk])).json()
        self.assertEqual(d['impresas_en_servidor'], 0)
        self.assertEqual(TrabajoImpresion.objects.filter(impreso_en__isnull=True).count(), 1)

    def test_precuenta_por_servidor(self):
        c = self._abrir()
        self._agregar(c, self.cerveza)
        self.client.post(reverse('salon:cuenta_pedir_precuenta', args=[c.pk]))
        with mock.patch('apps.salon.servicios.imprimir_en_servidor', return_value=True) as m:
            j = self._post(reverse('salon:cuenta_precuenta_servidor', args=[c.pk])).json()
        self.assertTrue(j['impresa'])
        self.assertEqual(m.call_args.args[1], 'ticket')
        self.client.force_login(self.mozo)
        self.assertEqual(self._post(reverse('salon:cuenta_precuenta_servidor', args=[c.pk])).status_code, 403)

    def test_servicio_sin_gestor_devuelve_false(self):
        from . import servicios
        with mock.patch('requests.post', side_effect=__import__('requests').ConnectionError):
            self.assertFalse(servicios.imprimir_en_servidor('x', 'ticket'))


# ---------------------------------------------------------------------
#  Cobro de la mesa a traves del POS
# ---------------------------------------------------------------------
from apps.ventas.models import CajaTurno, Venta


class CobroMesaTests(OperacionBase):
    def setUp(self):
        super().setUp()
        self.cerveza.stock_actual = 10
        self.cerveza.save()
        lista = ListaPrecio.objects.create(nombre='Salon')
        PrecioProducto.objects.create(producto=self.cerveza, lista_precio=lista, precio=Decimal('1500.00'))
        self.suc.lista_precio = lista
        self.suc.save()
        CajaTurno.objects.create(vendedor=self.cajero_u, sucursal=self.suc)
        self.cuenta = self._abrir(self.mozo)
        self._post(reverse('salon:cuenta_agregar', args=[self.cuenta.pk]), {'producto_id': self.cerveza.pk, 'cantidad': 2})
        self.client.force_login(self.cajero_u)

    def _cobrar(self, **extra):
        data = {'cuenta_salon_id': self.cuenta.pk, 'cuenta_total': 3000, 'accion_comprobante': 'ENVIAR',
                'metodo_pago': 'EFECTIVO', 'monto_recibido': 3000, 'items': []}
        data.update(extra)
        return self._post(reverse('ventas:procesar_venta_ajax'), data)

    def test_pos_carga_la_cuenta(self):
        r = self.client.get(reverse('ventas:pos') + f'?cuenta={self.cuenta.pk}')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Cobrando Mesa 1')
        self.assertEqual(r.context['cuenta_salon']['total'], 3000.0)

    def test_cobro_usa_el_cuadro_normal_de_emision_aunque_haya_cocina(self):
        self.config.modulo_cocina = True
        self.config.save()
        html = self.client.get(reverse('ventas:pos') + f'?cuenta={self.cuenta.pk}').content.decode()
        self.assertNotIn('Generar Precuenta (Cocina)', html)
        self.assertIn('Remito de Reparto', html)
        self.assertIn('Facturar Directo en ARCA', html)

    def test_menu_oculta_pos_e_impresion_a_roles_comunes(self):
        for user, ve in ((self.cajero_u, False), (self.mozo, False), (self.admin, True)):
            self.client.force_login(user)
            html = self.client.get(reverse('ventas:salon')).content.decode()
            self.assertEqual('Punto de Venta' in html, ve, user.username)
            self.assertEqual('Impresión de comandas' in html, ve, user.username)

    def test_el_mozo_no_cobra(self):
        self.client.force_login(self.mozo)
        CajaTurno.objects.create(vendedor=self.mozo, sucursal=self.suc)
        r = self.client.get(reverse('ventas:pos') + f'?cuenta={self.cuenta.pk}')
        self.assertRedirects(r, reverse('ventas:salon'), fetch_redirect_response=False)
        self.assertEqual(self._cobrar().status_code, 400)
        self.cuenta.refresh_from_db()
        self.assertEqual(self.cuenta.estado, 'ABIERTA')

    def test_cobro_cierra_la_cuenta_y_libera_la_mesa(self):
        r = self._cobrar()
        self.assertEqual(r.status_code, 200, r.content)
        j = r.json()
        self.assertIn(j['status'], ('success', 'warning'))
        self.cuenta.refresh_from_db()
        self.assertEqual(self.cuenta.estado, 'COBRADA')
        venta = Venta.objects.get(pk=j['venta_id'])
        self.assertEqual(self.cuenta.venta, venta)
        self.assertEqual(venta.total, Decimal('3000.00'))
        self.cerveza.refresh_from_db()
        self.assertEqual(self.cerveza.stock_actual, 8)   # el stock se descuenta recien al cobrar
        self.client.force_login(self.mozo)
        self.assertContains(self.client.get(reverse('salon:mesa', args=[self.mesa.pk])), 'Abrir mesa')

    def test_precios_y_items_salen_de_la_cuenta_no_del_navegador(self):
        trampa = [{'id': self.cerveza.pk, 'cantidad': 1, 'precio': 1, 'precio_salon': '1'}]
        j = self._cobrar(items=trampa).json()
        venta = Venta.objects.get(pk=j['venta_id'])
        det = venta.detalles.get()
        self.assertEqual((det.cantidad, det.precio_unitario), (2, Decimal('1500.00')))

    def test_si_la_cuenta_cambio_no_cobra(self):
        self.client.force_login(self.mozo)
        self._post(reverse('salon:cuenta_agregar', args=[self.cuenta.pk]), {'producto_id': self.cerveza.pk})
        self.client.force_login(self.cajero_u)
        r = self._cobrar()
        self.assertEqual(r.status_code, 400)
        self.assertIn('cambió', r.json()['message'])
        self.cuenta.refresh_from_db()
        self.assertEqual(self.cuenta.estado, 'ABIERTA')
        self.assertFalse(Venta.objects.exists())

    def test_no_se_cobra_dos_veces(self):
        self.assertEqual(self._cobrar().status_code, 200)
        r = self._cobrar()
        self.assertEqual(r.status_code, 400)
        self.assertEqual(Venta.objects.count(), 1)

    def test_venta_normal_sin_cuenta_no_cambia(self):
        r = self._post(reverse('ventas:procesar_venta_ajax'), {
            'accion_comprobante': 'ENVIAR', 'metodo_pago': 'EFECTIVO', 'monto_recibido': 1000,
            'items': [{'id': self.cerveza.pk, 'cantidad': 1, 'precio_salon': '1'}],
        })
        self.assertEqual(r.status_code, 200)
        det = Venta.objects.get(pk=r.json()['venta_id']).detalles.get()
        self.assertEqual(det.precio_unitario, self.cerveza.precio_venta)   # 'precio_salon' se ignora fuera del salon
        self.cuenta.refresh_from_db()
        self.assertEqual(self.cuenta.estado, 'ABIERTA')

    def test_cuenta_vacia_o_anulada(self):
        self.client.post(reverse('salon:cuenta_anular', args=[self.cuenta.pk]))
        r = self.client.get(reverse('ventas:pos') + f'?cuenta={self.cuenta.pk}')
        self.assertRedirects(r, reverse('ventas:salon'), fetch_redirect_response=False)


class PlanoInteractivoTests(OperacionBase):
    def test_mesas_sin_ubicar_tienen_posicion_por_defecto(self):
        Mesa.objects.create(zona=self.zona, nombre='2')
        r = self.client.get(reverse('ventas:salon'))
        for m in r.context['mesas']:
            self.assertTrue(0 < m['x'] < 100 and 0 < m['y'] < 100)
        self.assertEqual(len({(m['x'], m['y']) for m in r.context['mesas']}), 2)

    def test_guardar_posiciones_y_acotar(self):
        r = self._post(reverse('salon:plano_guardar', args=[self.salon.pk]),
                       {'mesas': [{'id': self.mesa.pk, 'x': 150, 'y': 40.5}]})
        self.assertTrue(r.json()['ok'])
        self.mesa.refresh_from_db()
        self.assertLessEqual(self.mesa.pos_x, 100)
        self.assertEqual(self.mesa.pos_y, 40.5)
        r = self.client.get(reverse('ventas:salon'))
        self.assertEqual(r.context['mesas'][0]['y'], 40.5)

    def test_guardar_ignora_mesas_de_otro_salon_y_basura(self):
        otro = Salon.objects.create(nombre='Otro', sucursal=self.suc)
        mo = Mesa.objects.create(zona=Zona.objects.create(salon=otro, nombre='Z'), nombre='9')
        r = self._post(reverse('salon:plano_guardar', args=[self.salon.pk]),
                       {'mesas': [{'id': mo.pk, 'x': 10, 'y': 10}, {'id': self.mesa.pk, 'x': 'abc', 'y': 1}]})
        self.assertEqual(r.json()['guardadas'], 0)
        mo.refresh_from_db()
        self.assertIsNone(mo.pos_x)

    def test_solo_admin_gerente_supervisor_editan(self):
        self.client.force_login(self.mozo)
        r = self._post(reverse('salon:plano_guardar', args=[self.salon.pk]), {'mesas': [{'id': self.mesa.pk, 'x': 5, 'y': 5}]})
        self.assertEqual(r.status_code, 403)
        self.mesa.refresh_from_db()
        self.assertIsNone(self.mesa.pos_x)
        self.assertFalse(self.client.get(reverse('ventas:salon')).context['puede_editar'])


class BuscadorProductosTests(OperacionBase):
    def _buscar(self, **params):
        return self.client.get(reverse('salon:productos_ajax'), dict(mesa=self.mesa.pk, **params)).json()['productos']

    def test_busca_desde_una_letra_y_sin_rubro(self):
        sin = Producto.objects.create(nombre='Coca Cola 500cc', precio_venta=Decimal('1500'))
        self.assertIn(sin.pk, [p['id'] for p in self._buscar(term='c')])
        self.assertIn(sin.pk, [p['id'] for p in self._buscar(categoria='sin')])
        self.assertNotIn(self.cerveza.pk, [p['id'] for p in self._buscar(categoria='sin')])

    def test_busca_por_codigo(self):
        self.cerveza.codigo_barra = '7790001'
        self.cerveza.save()
        r = self._buscar(term='7790001')
        self.assertEqual([p['id'] for p in r], [self.cerveza.pk])

    def test_cantidad_set(self):
        c = self._abrir()
        self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk, 'cantidad': 1})
        it = c.items.get()
        r = self._post(reverse('salon:cuenta_item', args=[c.pk, it.pk]), {'accion': 'set', 'cantidad': 5})
        self.assertTrue(r.json()['ok'])
        it.refresh_from_db()
        self.assertEqual(it.cantidad, 5)

    def test_agrega_producto_inactivo_como_el_pos(self):
        self.cerveza.activo = False
        self.cerveza.save()
        c = self._abrir()
        r = self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk, 'cantidad': 1})
        self.assertTrue(r.json()['ok'])
        self.assertEqual(c.items.count(), 1)


class MozoAntifraudeTests(OperacionBase):
    """El mozo no puede 'borrar' lo que el cliente ya vio en la precuenta ni anular una mesa con plata."""

    def _con_precuenta_impresa(self):
        c = self._abrir(self.mozo)
        self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk, 'cantidad': 2})
        self.client.post(reverse('salon:cuenta_pedir_precuenta', args=[c.pk]))
        self.client.force_login(self.cajero_u)
        self.client.post(reverse('salon:cuenta_precuenta_impresa', args=[c.pk]))
        self.client.force_login(self.mozo)
        return c

    def test_mozo_opera_el_salon_pero_no_cobra(self):
        self.client.force_login(self.mozo)
        self.assertEqual(self.client.get(reverse('ventas:salon')).status_code, 200)
        self.assertEqual(self.client.get(reverse('ventas:pos')).status_code, 302)

    def test_mozo_no_anula_cuenta_con_pedidos(self):
        c = self._abrir(self.mozo)
        self._post(reverse('salon:cuenta_agregar', args=[c.pk]), {'producto_id': self.cerveza.pk})
        self.client.post(reverse('salon:cuenta_anular', args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, 'ABIERTA')

    def test_con_precuenta_impresa_el_mozo_no_quita_ni_baja_ni_reabre_ni_anula(self):
        c = self._con_precuenta_impresa()
        it = c.items.get()
        for datos in ({'accion': 'quitar'}, {'accion': 'menos'}, {'accion': 'set', 'cantidad': 1}):
            r = self._post(reverse('salon:cuenta_item', args=[c.pk, it.pk]), datos)
            self.assertEqual(r.status_code, 403, datos)
        self.client.post(reverse('salon:cuenta_reabrir', args=[c.pk]))
        self.client.post(reverse('salon:cuenta_anular', args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, 'PRECUENTA')
        it.refresh_from_db()
        self.assertEqual(it.cantidad, 2)

    def test_con_precuenta_impresa_el_mozo_si_puede_sumar(self):
        c = self._con_precuenta_impresa()
        it = c.items.get()
        r = self._post(reverse('salon:cuenta_item', args=[c.pk, it.pk]), {'accion': 'set', 'cantidad': 3})
        self.assertTrue(r.json()['ok'])

    def test_el_cajero_si_puede_y_queda_registrado(self):
        c = self._con_precuenta_impresa()
        it = c.items.get()
        self.client.force_login(self.cajero_u)
        r = self._post(reverse('salon:cuenta_item', args=[c.pk, it.pk]), {'accion': 'menos'})
        self.assertTrue(r.json()['ok'])
        self.client.post(reverse('salon:cuenta_anular', args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, 'ANULADA')
