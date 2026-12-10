"""Qué roles se ofrecen según el modelo de negocio.

Con salón (restaurante) el que atiende las mesas es el Mozo y no existe el Vendedor;
sin salón es al revés. Un usuario que ya tiene el rol «del otro modelo» lo conserva en
su ficha para no cambiárselo sin querer.
"""
from apps.configuracion.models import EmpresaConfig


def roles_disponibles(roles, actual=None):
    config = EmpresaConfig.objects.first()
    con_salon = bool(config and config.modulo_salon)
    excluir = 'vendedor' if con_salon else 'mozo'
    return tuple(r for r in roles if r[0] != excluir or r[0] == actual)
