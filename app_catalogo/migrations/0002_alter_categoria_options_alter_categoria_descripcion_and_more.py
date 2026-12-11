from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('app_catalogo', '0001_initial'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='categoria',
            options={'ordering': ['nombre'], 'verbose_name': 'categoría', 'verbose_name_plural': 'categorías'},
        ),
        migrations.AlterField(
            model_name='categoria',
            name='descripcion',
            field=models.CharField(blank=True, max_length=200, verbose_name='Descripción'),
        ),
        migrations.AlterField(
            model_name='categoria',
            name='nombre',
            field=models.CharField(max_length=60, unique=True, verbose_name='Nombre de la categoría'),
        ),
        migrations.AlterField(
            model_name='servicio',
            name='tipo',
            field=models.CharField(choices=[('PELUQUERIA', 'Peluquería'), ('VETERINARIA', 'Veterinaria'), ('PASEO', 'Paseo')], max_length=12),
        ),
    ]
