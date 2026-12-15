import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('app_usuarios', '0002_alter_mascota_edad_anios_alter_perfil_direccion_and_more')]
    operations = [
        migrations.AlterField(
            model_name='mascota', name='edad_anios',
            field=models.PositiveSmallIntegerField(default=1, validators=[django.core.validators.MaxValueValidator(40)], verbose_name='Edad (años)'),
        ),
    ]
