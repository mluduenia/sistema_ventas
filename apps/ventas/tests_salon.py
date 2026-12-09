from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.configuracion.models import EmpresaConfig


class ModuloSalonTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_superuser(username='admin_t', password='x', email='a@a.com')
        self.client.force_login(self.user)
        self.config = EmpresaConfig.objects.first() or EmpresaConfig.objects.create()

    def test_salon_apagado_por_defecto(self):
        self.assertFalse(self.config.modulo_salon)

    def test_salon_apagado_redirige_y_no_aparece_en_menu(self):
        r = self.client.get(reverse('ventas:salon'))
        self.assertEqual(r.status_code, 302)
        r = self.client.get(reverse('ventas:lista_ventas'))
        self.assertNotContains(r, reverse('ventas:salon'))

    def test_salon_activo_muestra_pantalla_y_menu(self):
        self.config.modulo_salon = True
        self.config.save()
        r = self.client.get(reverse('ventas:salon'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Salón')
        r = self.client.get(reverse('ventas:lista_ventas'))
        self.assertContains(r, reverse('ventas:salon'))

    def test_activar_desde_modulos_negocio(self):
        r = self.client.post(reverse('configuracion:modulos_negocio'), {
            'modo_negocio': 'CUSTOM', 'modulo_punto_venta': 'on', 'modulo_salon': 'on',
        })
        self.assertEqual(r.status_code, 302)
        self.config.refresh_from_db()
        self.assertTrue(self.config.modulo_salon)
        self.client.post(reverse('configuracion:modulos_negocio'), {
            'modo_negocio': 'CUSTOM', 'modulo_punto_venta': 'on',
        })
        self.config.refresh_from_db()
        self.assertFalse(self.config.modulo_salon)

    def test_preset_apaga_salon(self):
        self.config.modulo_salon = True
        self.config.save()
        self.client.post(reverse('configuracion:modulos_negocio'), {'modo_negocio': 'LOCAL'})
        self.config.refresh_from_db()
        self.assertFalse(self.config.modulo_salon)
