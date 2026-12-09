from django.conf import settings
from django.db import models

class Auditoria(models.Model):
    usuario = models.CharField(max_length=100, blank=True, null=True)
    accion = models.CharField(max_length=255)
    fecha = models.DateTimeField(auto_now_add=True)
    detalles = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name = 'Auditoría'
        verbose_name_plural = 'Auditorías'

    def __str__(self):
        return f"{self.accion} - {self.usuario} ({self.fecha})"


class PreferenciaAccesos(models.Model):
    """Cómo ordena y qué oculta cada usuario en los accesos rápidos de su dashboard."""
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='pref_accesos')
    orden = models.JSONField(default=list, blank=True)
    ocultos = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"Accesos de {self.usuario}"
