from django.db import migrations


def anadir_rama_grupo(apps, schema_editor):
    rama = apps.get_model('grupo', 'rama')
    ramas = rama.objects.using(schema_editor.connection.alias)
    if not ramas.filter(nombre__iexact='Grupo').update(color='#6B7280'):
        ramas.create(nombre='Grupo', color='#6B7280')


class Migration(migrations.Migration):
    dependencies = [('grupo', '0004_grupo_y_panoleta')]

    operations = [migrations.RunPython(anadir_rama_grupo, migrations.RunPython.noop)]
