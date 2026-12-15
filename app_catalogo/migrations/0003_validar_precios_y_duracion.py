from django.core.validators import MinValueValidator
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('app_catalogo', '0002_alter_categoria_options_alter_categoria_descripcion_and_more')]
    operations = [
        migrations.AlterField('producto', 'precio', models.DecimalField(decimal_places=2, max_digits=10, validators=[MinValueValidator(0.01)])),
        migrations.AlterField('producto', 'stock', models.PositiveIntegerField(default=0, validators=[MinValueValidator(1)], verbose_name='Unidades en inventario')),
        migrations.AlterField('servicio', 'precio', models.DecimalField(decimal_places=2, max_digits=10, validators=[MinValueValidator(0.01)])),
        migrations.AlterField('servicio', 'duracion_minutos', models.PositiveIntegerField(default=60, validators=[MinValueValidator(1)], verbose_name='Duración (minutos)')),
    ]
