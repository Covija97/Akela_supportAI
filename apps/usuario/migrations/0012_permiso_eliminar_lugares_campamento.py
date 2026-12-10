from django.db import migrations, models


def activar_permiso_para_admin(apps, schema_editor):
    permisos = apps.get_model('usuario', 'PermisosRol')
    permisos.objects.using(schema_editor.connection.alias).filter(rol='admin').update(
        eliminar_lugares_campamento=True,
    )


class Migration(migrations.Migration):
    dependencies = [
        ('usuario', '0011_permisos_rutas'),
    ]

    operations = [
        migrations.AddField(
            model_name='permisosrol',
            name='eliminar_lugares_campamento',
            field=models.BooleanField(default=False, verbose_name='Eliminar lugares de campamento'),
        ),
        migrations.RunPython(activar_permiso_para_admin, migrations.RunPython.noop),
    ]
