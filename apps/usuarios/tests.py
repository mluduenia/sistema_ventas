from django.test import TestCase

from apps.usuarios.models import Usuario



class RolesPorModeloTests(TestCase):
    def test_con_salon_mozo_y_sin_vendedor(self):
        from apps.configuracion.models import EmpresaConfig
        from apps.usuarios.roles import roles_disponibles
        cfg = EmpresaConfig.objects.first() or EmpresaConfig.objects.create()
        cfg.modulo_salon = True
        cfg.save()
        codigos = [r[0] for r in roles_disponibles(Usuario.ROLES)]
        self.assertIn('mozo', codigos)
        self.assertNotIn('vendedor', codigos)
        self.assertIn('vendedor', [r[0] for r in roles_disponibles(Usuario.ROLES, 'vendedor')])  # no se lo sacamos a quien ya lo tiene
        cfg.modulo_salon = False
        cfg.save()
        codigos = [r[0] for r in roles_disponibles(Usuario.ROLES)]
        self.assertIn('vendedor', codigos)
        self.assertNotIn('mozo', codigos)
