from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('configuracion', '0014_logo_ticket'),
    ]

    operations = [
        migrations.AddField(
            model_name='empresaconfig',
            name='modulo_salon',
            field=models.BooleanField(
                default=False,
                help_text='Habilita el salón: mesas, cuentas abiertas y atención por mozo.',
                verbose_name='Módulo Salón (mesas)',
            ),
        ),
    ]
