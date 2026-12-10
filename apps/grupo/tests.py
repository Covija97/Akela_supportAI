from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from apps.usuario.models import Perfil

from .models import grupo


class GrupoTests(TestCase):
    def test_pagina_del_grupo_muestra_logo_y_colores(self):
        usuario = get_user_model().objects.create_user(username='scout')
        mi_grupo = grupo.objects.create(
            nombre='Mi grupo scout',
            imagen='static/imagenes/logosGrupos/logojeyma.png',
            color_principal='#B72240',
            color_secundario='#FFFFFF',
            color_terciario='#214A32',
        )
        Perfil.objects.create(user=usuario, grupo=mi_grupo)
        self.client.force_login(usuario)
        response = self.client.get(reverse('grupo:grupo'))
        self.assertContains(response, '<h1 class="h2 mb-0">Grupo Scout Mi grupo scout</h1>', html=True)
        self.assertContains(response, '/static/imagenes/logosGrupos/logojeyma.png')
        self.assertContains(response, '#B72240')
        self.assertContains(response, '#FFFFFF')
        self.assertContains(response, '--panoleta-fondo: #B72240; --panoleta-franja: #FFFFFF; --panoleta-ribete: #214A32;')

    def test_solo_administradores_pueden_gestionar_grupos(self):
        usuarios = get_user_model().objects
        usuario = usuarios.create_user(username='personal', is_staff=True)
        usuario.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='grupo', content_type__model='grupo'
        ))
        mi_grupo = grupo.objects.create(nombre='Tropa')
        Perfil.objects.create(user=usuario, grupo=mi_grupo)
        editar = reverse('grupo:grupo_editar', args=[mi_grupo.pk])
        gestion = reverse('admin:grupo_grupo_changelist')
        self.client.force_login(usuario)
        self.assertNotContains(self.client.get(reverse('grupo:grupo')), editar)
        self.assertEqual(self.client.post(editar, {'nombre': 'Cambio'}).status_code, 403)
        self.assertEqual(self.client.get(gestion).status_code, 403)
        self.assertEqual(self.client.get(reverse('grupo:grupos')).status_code, 403)
        self.assertEqual(
            self.client.post(reverse('grupo:grupo_nuevo'), {'nombre': 'Intruso'}).status_code,
            403,
        )

    def test_administrador_puede_editar_alta_y_baja(self):
        administrador = get_user_model().objects.create_superuser(username='responsable')
        mi_grupo = grupo.objects.create(
            nombre='Tropa', imagen='static/imagenes/logosGrupos/logojeyma.png',
        )
        Perfil.objects.create(user=administrador, grupo=mi_grupo)
        self.client.force_login(administrador)
        ficha = reverse('grupo:grupo')
        editar = reverse('grupo:grupo_editar', args=[mi_grupo.pk])
        alta = reverse('grupo:grupo_nuevo')
        respuesta = self.client.get(ficha)
        self.assertContains(respuesta, editar)
        self.assertContains(respuesta, alta)
        listado = reverse('grupo:grupos')
        self.assertContains(respuesta, listado)
        tabla = self.client.get(listado, {'q': 'Tropa'})
        self.assertContains(tabla, 'gestion-tabla')
        self.assertContains(tabla, editar)
        self.assertContains(tabla, alta)
        self.assertContains(self.client.get(editar), 'type="color"', count=3)
        self.assertContains(self.client.get(alta), 'type="color"', count=3)
        self.assertContains(self.client.get(reverse('admin:grupo_grupo_add')), 'type="color"', count=3)
        self.assertRedirects(
            self.client.post(editar, {
                'nombre': 'Tropa Nueva',
                'color_principal_0': '#aabbcc',
                'color_secundario_0': '#000000',
                'color_secundario_1': 'on',
            }),
            ficha,
        )
        respuesta = self.client.get(ficha)
        self.assertContains(respuesta, 'Tropa Nueva')
        self.assertContains(respuesta, '#aabbcc')
        mi_grupo.refresh_from_db()
        self.assertEqual(mi_grupo.color_secundario, '')
        self.assertContains(respuesta, 'logojeyma.png')
        imagen = BytesIO()
        Image.new('RGB', (1, 1)).save(imagen, format='PNG')
        logo = SimpleUploadedFile('logo-nuevo.png', imagen.getvalue(), content_type='image/png')
        with TemporaryDirectory() as directorio, self.settings(MEDIA_ROOT=directorio):
            self.assertRedirects(
                self.client.post(editar, {'nombre': 'Tropa Nueva', 'imagen': logo}),
                ficha,
            )
            mi_grupo.refresh_from_db()
            self.assertTrue(mi_grupo.imagen.storage.exists(mi_grupo.imagen.name))
            self.assertContains(self.client.get(ficha), 'logo-nuevo.png')
        nuevo_logo = SimpleUploadedFile('grupo-nuevo.png', imagen.getvalue(), content_type='image/png')
        with TemporaryDirectory() as directorio, self.settings(MEDIA_ROOT=directorio):
            self.assertRedirects(self.client.post(alta, {
                'nombre': 'Grupo nuevo',
                'imagen': nuevo_logo,
                'color_principal_0': '#542895',
            }), listado)
            nuevo = grupo.objects.get(nombre='Grupo nuevo')
            self.assertEqual(nuevo.color_principal, '#542895')
            self.assertTrue(nuevo.imagen.storage.exists(nuevo.imagen.name))
        baja = reverse('admin:grupo_grupo_delete', args=[nuevo.pk])
        self.assertEqual(self.client.post(baja, {'post': 'yes'}).status_code, 302)
        self.assertFalse(grupo.objects.filter(pk=nuevo.pk).exists())
        baja_asignado = reverse('admin:grupo_grupo_delete', args=[mi_grupo.pk])
        self.assertEqual(self.client.post(baja_asignado, {'post': 'yes'}).status_code, 200)
        self.assertTrue(grupo.objects.filter(pk=mi_grupo.pk).exists())
