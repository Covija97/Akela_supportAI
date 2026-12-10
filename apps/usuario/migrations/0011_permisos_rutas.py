from django.db import migrations, models


def activar_permisos_para_admin(apps, schema_editor):
    permisos = apps.get_model('usuario', 'PermisosRol')
    permisos.objects.using(schema_editor.connection.alias).filter(rol='admin').update(
        crear_rutas=True, eliminar_rutas=True,
    )


class Migration(migrations.Migration):
    dependencies = [
        ('usuario', '0010_selector_alcance_programaciones'),
    ]

    operations = [
        migrations.AddField(
            model_name='permisosrol',
            name='crear_rutas',
            field=models.BooleanField(default=False, verbose_name='Crear rutas'),
        ),
        migrations.AddField(
            model_name='permisosrol',
            name='eliminar_rutas',
            field=models.BooleanField(default=False, verbose_name='Eliminar rutas'),
        ),
        migrations.RunPython(activar_permisos_para_admin, migrations.RunPython.noop),
    ]
