import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('app_agenda', '0001_initial'),
        ('app_catalogo', '0003_validar_precios_y_duracion'),
        ('app_pedidos', '0001_initial'),
    ]
    operations = [
        migrations.AlterField(
            model_name='detallepedido', name='producto',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='app_catalogo.producto'),
        ),
        migrations.AddField(
            model_name='detallepedido', name='servicio',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='app_catalogo.servicio'),
        ),
        migrations.AddField(
            model_name='detallepedido', name='cita',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='app_agenda.cita'),
        ),
        migrations.AlterField(
            model_name='detallepedido', name='cantidad',
            field=models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)]),
        ),
    ]
