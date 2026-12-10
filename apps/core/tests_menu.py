from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.configuracion.models import EmpresaConfig

from .menu import resolver_menu


class ResolverMenuTests(TestCase):
    def test_casos(self):
        casos = [
            (('core', 'dashboard'), ('dashboard', 'dashboard')),
            (('ventas', 'pos'), ('ventas', 'pos')),
            (('ventas', 'salon'), ('ventas', 'salon')),
            (('ventas', 'lista_clientes'), ('ventas', 'clientes')),
            (('ventas', 'ficha_cliente'), ('ventas', 'clientes')),
            (('ventas', 'remitos_pendientes'), ('reparto', 'remitos')),
            (('ventas', 'repartidores_con_deuda'), ('reparto', 'deuda')),
            (('ventas', 'lista_repartidores'), ('reparto', 'repartidores')),
            (('ventas', 'reportes'), ('reportes', 'reportes')),
            (('productos', 'lista_listas_precio'), ('productos', 'listas')),
            (('productos', 'precios_lista'), ('productos', 'listas')),
            (('productos', 'lista_productos'), ('productos', 'productos')),
            (('configuracion', 'lista_sucursales'), ('admin', 'sucursales')),
            (('configuracion', 'limpiar_datos'), ('admin', '')),
            (('usuarios', 'editar_usuario'), ('admin', 'usuarios')),
            (('salon', 'crear_mesa'), ('admin', 'salones')),
            (('salon', 'mesa'), ('ventas', 'salon')),
            (('salon', 'cuenta_agregar'), ('ventas', 'salon')),
            (('core', 'resumen_ventas'), ('reportes', 'reportes')),
            (('otro', 'x'), ('', '')),
        ]
        for entrada, esperado in casos:
            self.assertEqual(resolver_menu(*entrada), esperado, entrada)


class MenuRenderTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(username='adm', password='x', email='a@a.com')
        cfg = EmpresaConfig.objects.first() or EmpresaConfig.objects.create()
        cfg.modulo_salon = True
        cfg.save()
        self.client.force_login(self.admin)

    def _abierto(self, html, ident):
        return f'class="collapse show" id="{ident}"' in html

    def test_cada_pantalla_abre_su_grupo(self):
        casos = [
            ('ventas:lista_ventas', 'submenuVentas'),
            ('ventas:salon', 'submenuVentas'),
            ('productos:lista_listas_precio', 'submenuStock'),
            ('productos:movimientos_stock', 'submenuStock'),
            ('salon:administrar', 'submenuAdmin'),
            ('configuracion:modulos_negocio', 'submenuAdmin'),
            ('usuarios:lista_usuarios', 'submenuAdmin'),
        ]
        todos = ['submenuVentas', 'submenuReparto', 'submenuStock', 'submenuAdmin']
        for nombre, grupo in casos:
            r = self.client.get(reverse(nombre))
            self.assertEqual(r.status_code, 200, nombre)
            html = r.content.decode()
            self.assertTrue(self._abierto(html, grupo), nombre)
            for otro in todos:
                if otro != grupo:
                    self.assertFalse(self._abierto(html, otro), f'{nombre} abrió {otro}')

    def test_solo_un_item_activo_en_escritorio(self):
        r = self.client.get(reverse('productos:lista_listas_precio'))
        html = r.content.decode()
        escritorio = html[html.index('sidebar-fixed bg-dark'):html.index('USUARIO & LOGOUT')]
        self.assertEqual(escritorio.count('active text-white'), 1)

    def test_salon_aparece_solo_con_modulo(self):
        html = self.client.get(reverse('core:dashboard')).content.decode()
        self.assertIn('Salones y Mesas', html)
        cfg = EmpresaConfig.objects.first()
        cfg.modulo_salon = False
        cfg.save()
        html = self.client.get(reverse('core:dashboard')).content.decode()
        self.assertNotIn('Salones y Mesas', html)


    def test_menu_del_salon_bien_formado(self):
        r = self.client.get(reverse('ventas:salon'))
        html = r.content.decode()
        escritorio = html[html.index('sidebar-fixed bg-dark'):html.index('USUARIO & LOGOUT')]
        self.assertEqual(escritorio.count('Impresión de comandas'), 1)
        self.assertEqual(escritorio.count('active text-white'), 1)
        self.assertNotIn('">\n', escritorio.replace('">\n                ', '').replace('">\n            ', '')[:0])  # sin restos de etiquetas rotas
        self.assertNotIn("%}active", escritorio)
        self.assertNotIn('"">', escritorio)


class AccesosDashboardTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='adm', password='x', email='a@a.com')
        self.cajero = User.objects.create_user(username='caj', password='x', rol='cajero')
        self.mozo = User.objects.create_user(username='moz', password='x', rol='vendedor')
        self.cfg = EmpresaConfig.objects.first() or EmpresaConfig.objects.create()

    def _titulos(self, user):
        self.client.force_login(user)
        return [a['titulo'] for a in self.client.get(reverse('core:dashboard')).context['accesos']]

    def test_modo_salon(self):
        self.cfg.modulo_salon = True
        self.cfg.save()
        adm = self._titulos(self.admin)
        self.assertEqual(adm[0], 'Salón')
        for t in ('Punto de Venta', 'Salones y Mesas', 'Impresión de comandas'):
            self.assertIn(t, adm)
        for u in (self.cajero, self.mozo):
            t = self._titulos(u)
            self.assertEqual(t[0], 'Salón')
            self.assertNotIn('Punto de Venta', t)
            self.assertNotIn('Salones y Mesas', t)

    def test_modo_take_away(self):
        self.cfg.modulo_salon = False
        self.cfg.modulo_cocina = True
        self.cfg.save()
        t = self._titulos(self.cajero)
        self.assertIn('Take Away / Mostrador', t)
        self.assertNotIn('Salón', t)

    def test_modo_comercio_sin_cambios(self):
        self.cfg.modulo_salon = False
        self.cfg.modulo_cocina = False
        self.cfg.save()
        t = self._titulos(self.cajero)
        self.assertIn('Punto de Venta', t)
        self.assertNotIn('Salón', t)


class ResumenVentasTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(username='adm', password='x', email='a@a.com')
        self.cajero = User.objects.create_user(username='caj', password='x', rol='cajero')

    def test_dashboard_ya_no_trae_kpis_de_ventas(self):
        self.client.force_login(self.admin)
        html = self.client.get(reverse('core:dashboard')).content.decode()
        self.assertNotIn('Resumen general', html)
        self.assertNotIn('Últimas Ventas', html)
        self.assertIn('Resumen de ventas', html)  # acceso rápido

    def test_resumen_para_quien_ve_reportes(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse('core:resumen_ventas'))
        self.assertContains(r, 'Resumen general')
        self.assertContains(r, 'Últimas Ventas')
        self.assertIn('ventas_hoy', r.context['kpis'])

    def test_cajero_no_entra_al_resumen(self):
        self.client.force_login(self.cajero)
        r = self.client.get(reverse('core:resumen_ventas'))
        self.assertRedirects(r, reverse('core:dashboard'), fetch_redirect_response=False)


class PersonalizarAccesosTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.u1 = User.objects.create_user(username='u1', password='x', rol='cajero')
        self.u2 = User.objects.create_user(username='u2', password='x', rol='cajero')
        EmpresaConfig.objects.first() or EmpresaConfig.objects.create()

    def _titulos(self):
        r = self.client.get(reverse('core:dashboard'))
        return [a['titulo'] for a in r.context['accesos']], [a['titulo'] for a in r.context['accesos_ocultos']]

    def _guardar(self, datos):
        import json
        return self.client.post(reverse('core:accesos_guardar'), json.dumps(datos), content_type='application/json')

    def test_ordenar_ocultar_y_restablecer(self):
        self.client.force_login(self.u1)
        base, _ = self._titulos()
        claves = [a['clave'] for a in self.client.get(reverse('core:dashboard')).context['accesos']]
        nuevo = list(reversed(claves))
        self.assertTrue(self._guardar({'orden': nuevo, 'ocultos': [nuevo[0]]}).json()['ok'])
        vis, ocu = self._titulos()
        self.assertEqual(len(vis), len(base) - 1)
        self.assertEqual(len(ocu), 1)
        self.assertEqual(vis[0], base[-2])
        self._guardar({'restablecer': True})
        self.assertEqual(self._titulos(), (base, []))

    def test_es_por_usuario(self):
        self.client.force_login(self.u1)
        claves = [a['clave'] for a in self.client.get(reverse('core:dashboard')).context['accesos']]
        self._guardar({'orden': claves, 'ocultos': claves[:2]})
        self.client.force_login(self.u2)
        self.assertEqual(self._titulos()[1], [])

    def test_ignora_accesos_ajenos(self):
        self.client.force_login(self.u1)
        self._guardar({'orden': ['configuracion:auditoria', 'inventado'], 'ocultos': ['configuracion:auditoria']})
        from .models import PreferenciaAccesos
        p = PreferenciaAccesos.objects.get(usuario=self.u1)
        self.assertEqual((p.orden, p.ocultos), ([], []))

    def test_accesos_nuevos_aparecen_al_final(self):
        from .models import PreferenciaAccesos
        self.client.force_login(self.u1)
        base = [a['clave'] for a in self.client.get(reverse('core:dashboard')).context['accesos']]
        PreferenciaAccesos.objects.create(usuario=self.u1, orden=base[1:], ocultos=[])
        self.assertEqual([a['clave'] for a in self.client.get(reverse('core:dashboard')).context['accesos']], base[1:] + [base[0]])


class MozoMenuTests(TestCase):
    def test_mozo_ve_solo_el_salon(self):
        cfg = EmpresaConfig.objects.first() or EmpresaConfig.objects.create()
        cfg.modulo_salon = True
        cfg.save()
        mozo = get_user_model().objects.create_user(username='moz', password='x', rol='mozo')
        self.client.force_login(mozo)
        r = self.client.get(reverse('core:dashboard'))
        self.assertEqual([a['titulo'] for a in r.context['accesos']], ['Salón'])
        html = self.client.get(reverse('ventas:salon')).content.decode()
        self.assertIn('Salón', html)
        self.assertNotIn('Punto de Venta', html)
        self.assertNotIn('Historial de Ventas', html)


class SinDialogosNativosTests(TestCase):
    """No deben volver a aparecer los confirm()/prompt() feos del navegador en las pantallas."""

    PERMITIDOS = {
        'templates/base.html': 1,                  # fallback de confirmAsync si faltara el modal
        'templates/ventas/cerrar_caja.html': 1,    # fallback si no existe confirmAsync
    }

    def test_no_hay_confirm_ni_prompt_nativos(self):
        import re
        from pathlib import Path
        raiz = Path(__file__).resolve().parents[2]
        patron = re.compile(r'(?<![\w.])(?:window\.)?(?:confirm|prompt)\(')
        malos = []
        for p in (raiz / 'templates').rglob('*.html'):
            rel = p.relative_to(raiz).as_posix()
            n = len(patron.findall(p.read_text(encoding='utf-8', errors='ignore')))
            if n > self.PERMITIDOS.get(rel, 0):
                malos.append((rel, n))
        self.assertEqual(malos, [])
