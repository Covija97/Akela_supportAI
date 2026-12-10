from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.usuario.models import AlcanceProgramaciones, RolCuenta

from .models import LugarCampamento, Ruta


class LugaresCampamentoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        usuarios = get_user_model().objects
        cls.admin = usuarios.create_superuser(username='admin-campamentos')
        cls.miembro = usuarios.create_user(username='scout')

    def test_rutas_se_guardan_y_solo_admin_puede_editarlas(self):
        alta = reverse('campamentos:ruta_nueva')
        listado = reverse('campamentos:rutas')
        datos = {'nombre': 'Ruta del pinar', 'descripcion': 'Salida desde el campamento',
                 'puntos': '[[37.26, -6.95], [37.27, -6.94]]'}
        self.client.force_login(self.miembro)
        self.assertEqual(self.client.post(alta, datos).status_code, 403)
        self.client.force_login(self.admin)
        respuesta = self.client.post(alta, {**datos, 'puntos': '[[37.26, -6.95]]'})
        self.assertIn('puntos', respuesta.context['form'].errors)
        self.assertFalse(Ruta.objects.exists())
        self.assertEqual(self.client.post(alta, datos).status_code, 302)
        ruta = Ruta.objects.get()
        detalle = reverse('campamentos:ruta_detalle', args=[ruta.pk])
        editar = reverse('campamentos:ruta_editar', args=[ruta.pk])
        pagina = self.client.get(listado)
        self.assertContains(pagina, detalle)
        self.assertContains(pagina, 'data-mapa-campamentos="rutas"')
        self.assertContains(pagina, 'leaflet.js')
        self.assertNotContains(pagina, editar)
        self.assertNotContains(pagina, 'Ver en el mapa')
        self.assertContains(self.client.get(detalle), editar)
        self.assertContains(self.client.get(editar), 'Deshacer último punto')
        self.assertRedirects(self.client.post(editar, {**datos, 'nombre': 'Pinar'}),
                             detalle)
        self.client.force_login(self.miembro)
        respuesta = self.client.get(listado)
        self.assertContains(respuesta, 'Pinar')
        self.assertNotContains(respuesta, editar)
        self.assertNotContains(self.client.get(detalle), editar)
        self.assertEqual(respuesta.context['trazados'][0]['puntos'], [[37.26, -6.95], [37.27, -6.94]])

    def test_creacion_y_borrado_de_rutas_se_configuran_por_rol(self):
        ruta = Ruta.objects.create(nombre='Ruta del pinar', puntos=[[37.26, -6.95], [37.27, -6.94]])
        alta = reverse('campamentos:ruta_nueva')
        eliminar = reverse('campamentos:ruta_eliminar', args=[ruta.pk])
        detalle = reverse('campamentos:ruta_detalle', args=[ruta.pk])
        listado = reverse('campamentos:rutas')
        rol = reverse('usuario:roles_editar', args=[RolCuenta.RESPONSABLE])
        datos = {'nombre': 'Ruta nueva', 'puntos': '[[37.26, -6.95], [37.27, -6.94]]'}

        self.client.force_login(self.miembro)
        self.assertNotContains(self.client.get(listado), eliminar)
        self.assertEqual(self.client.post(eliminar).status_code, 403)
        self.assertEqual(self.client.post(alta, datos).status_code, 403)

        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(listado), eliminar)
        self.assertContains(self.client.get(detalle), f'data-confirmar-borrado="confirmar-ruta-{ruta.pk}"')
        self.assertRedirects(self.client.post(rol, {
            'alcance_programaciones': AlcanceProgramaciones.RAMA,
            'crear_rutas': 'on',
        }), rol)

        self.client.force_login(self.miembro)
        self.assertContains(self.client.get(listado), alta)
        self.assertEqual(self.client.post(alta, datos).status_code, 302)
        self.assertEqual(self.client.post(eliminar).status_code, 403)

        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(rol, {
            'alcance_programaciones': AlcanceProgramaciones.RAMA,
            'eliminar_rutas': 'on',
        }), rol)

        self.client.force_login(self.miembro)
        respuesta = self.client.get(detalle)
        self.assertContains(respuesta, f'<dialog id="confirmar-ruta-{ruta.pk}"')
        self.assertContains(respuesta, eliminar)
        self.assertNotContains(respuesta, alta)
        self.assertEqual(self.client.post(alta, datos).status_code, 403)
        self.assertEqual(self.client.get(eliminar).status_code, 405)
        self.assertTrue(Ruta.objects.filter(pk=ruta.pk).exists())
        self.assertRedirects(self.client.post(eliminar), listado)
        self.assertFalse(Ruta.objects.filter(pk=ruta.pk).exists())

    def test_lugares_muestran_rutas_cercanas_ordenadas_por_distancia_al_trazado(self):
        lugar = LugarCampamento.objects.create(nombre='Campamento', latitud=37, longitud=-6)
        otro = LugarCampamento.objects.create(nombre='Otro campamento', latitud=39, longitud=-6)
        # Los dos extremos están a más de 10 km, pero el tramo pasa junto al campamento.
        paso = Ruta.objects.create(nombre='Por el campamento', puntos=[[37, -6.2], [37, -5.8]])
        cercana = Ruta.objects.create(nombre='Por la loma', puntos=[[37.04, -6.02], [37.04, -5.98]])
        lejana = Ruta.objects.create(nombre='Ruta lejana', puntos=[[37.2, -6], [37.3, -6]])

        self.client.force_login(self.miembro)
        enlace_lugar = reverse('campamentos:lugar_detalle', args=[lugar.pk])
        listado = self.client.get(reverse('campamentos:lugares'))
        self.assertContains(listado, enlace_lugar)
        self.assertNotContains(listado, 'Rutas cercanas')
        respuesta = self.client.get(enlace_lugar)
        rutas_campamento = respuesta.context['rutas_cercanas']
        self.assertEqual([ruta for ruta, _ in rutas_campamento], [paso, cercana])
        self.assertAlmostEqual(rutas_campamento[0][1], 0)
        self.assertEqual(self.client.get(reverse('campamentos:lugar_detalle', args=[otro.pk])).context['rutas_cercanas'], [])
        enlace_ruta = reverse('campamentos:ruta_detalle', args=[paso.pk])
        self.assertContains(respuesta, enlace_ruta)
        self.assertContains(respuesta, reverse('campamentos:ruta_detalle', args=[cercana.pk]))
        self.assertNotContains(respuesta, reverse('campamentos:ruta_detalle', args=[lejana.pk]))
        detalle_ruta = self.client.get(enlace_ruta)
        self.assertContains(detalle_ruta, 'data-mapa-campamentos="rutas"')
        self.assertContains(detalle_ruta, 'Perfil de alturas')
        self.assertEqual(detalle_ruta.context['trazados'], [{'id': paso.pk, 'puntos': paso.puntos}])

    def test_fotos_del_lugar_se_suben_como_admin_y_se_consultan_desde_su_ficha(self):
        lugar = LugarCampamento.objects.create(nombre='Campamento', latitud=37, longitud=-6)
        otro = LugarCampamento.objects.create(nombre='Otro campamento', latitud=39, longitud=-6)
        ficha = reverse('campamentos:lugar_detalle', args=[lugar.pk])
        self.client.force_login(self.miembro)
        self.assertNotContains(self.client.get(ficha), 'Añadir foto')
        self.assertEqual(self.client.post(ficha).status_code, 403)

        self.client.force_login(self.admin)
        invalida = SimpleUploadedFile('foto.png', b'No es una imagen', content_type='image/png')
        self.assertIn('imagen', self.client.post(ficha, {'imagen': invalida}).context['form_foto'].errors)
        self.assertFalse(lugar.fotos.exists())

        with TemporaryDirectory() as directorio, self.settings(MEDIA_ROOT=directorio):
            imagen = BytesIO()
            Image.new('RGB', (2, 2)).save(imagen, format='PNG')
            datos = imagen.getvalue()
            archivo = SimpleUploadedFile('comedor.png', datos, content_type='image/png')
            self.assertRedirects(self.client.post(ficha, {'imagen': archivo, 'descripcion': 'Comedor'}), f'{ficha}#fotos')
            foto = lugar.fotos.get()
            enlace = reverse('campamentos:lugar_foto', args=[lugar.pk, foto.pk])
            self.client.force_login(self.miembro)
            self.assertContains(self.client.get(ficha), enlace)
            self.assertContains(self.client.get(ficha), 'Comedor')
            respuesta = self.client.get(enlace)
            self.assertEqual(respuesta['Content-Type'], 'image/png')
            self.assertEqual(b''.join(respuesta.streaming_content), datos)
            self.assertEqual(self.client.get(reverse('campamentos:lugar_foto', args=[otro.pk, foto.pk])).status_code, 404)

    def test_eliminar_lugar_exige_permiso_del_rol_y_borra_sus_fotos(self):
        lugar = LugarCampamento.objects.create(nombre='Campamento', latitud=37, longitud=-6)
        lugar_id = lugar.pk
        detalle = reverse('campamentos:lugar_detalle', args=[lugar_id])
        eliminar = reverse('campamentos:lugar_eliminar', args=[lugar_id])
        roles = reverse('usuario:roles_editar', args=[RolCuenta.RESPONSABLE])

        self.client.force_login(self.miembro)
        self.assertNotContains(self.client.get(detalle), eliminar)
        self.assertEqual(self.client.post(eliminar).status_code, 403)

        self.client.force_login(self.admin)
        self.assertContains(self.client.get(detalle), eliminar)
        self.assertContains(self.client.get(roles), 'Eliminar lugares de campamento')
        self.assertRedirects(self.client.post(roles, {
            'alcance_programaciones': AlcanceProgramaciones.RAMA,
            'eliminar_lugares_campamento': 'on',
        }), roles)

        self.client.force_login(self.miembro)
        self.assertContains(self.client.get(detalle), 'data-confirmar-borrado="confirmar-lugar"')
        self.assertEqual(self.client.get(eliminar).status_code, 405)
        self.assertTrue(LugarCampamento.objects.filter(pk=lugar_id).exists())
        with TemporaryDirectory() as directorio, self.settings(MEDIA_ROOT=directorio):
            foto = lugar.fotos.create(imagen=ContentFile(b'foto de prueba', name='refugio.jpg'))
            self.assertTrue(foto.imagen.storage.exists(foto.imagen.name))
            with self.captureOnCommitCallbacks(execute=True):
                self.assertRedirects(self.client.post(eliminar), reverse('campamentos:lugares'))
            self.assertFalse(foto.imagen.storage.exists(foto.imagen.name))
            self.assertFalse(lugar.fotos.exists())
            self.assertFalse(LugarCampamento.objects.filter(pk=lugar_id).exists())

    def test_crear_editar_y_consultar_lugar_en_el_mapa(self):
        self.client.force_login(self.admin)
        alta = reverse('campamentos:lugar_nuevo')
        listado = reverse('campamentos:lugares')
        datos = {
            'nombre': 'Campamento de prueba',
            'ubicacion': 'Camino del Pinar',
            'provincia': '21',
            'localidad': '21041',
            'latitud': '37.260000',
            'longitud': '-6.950000',
            'instalaciones': ['Aseos', 'Duchas', 'Agua potable'],
        }
        formulario = self.client.get(alta)
        self.assertContains(formulario, 'data-mapa-campamentos="edicion"')
        self.assertContains(formulario, 'data-abrir-selector', count=2)
        self.assertContains(formulario, 'campamentos-selectores.js')
        self.assertContains(formulario, 'name="provincia"')
        self.assertContains(formulario, 'name="localidad"')
        self.assertEqual(self.client.post(alta, datos).status_code, 302)
        lugar = LugarCampamento.objects.get()
        self.assertEqual(lugar.provincia, '21')
        self.assertEqual(lugar.localidad, '21041')
        destino = f'{listado}#lugar-{lugar.pk}'
        editar = reverse('campamentos:lugar_editar', args=[lugar.pk])
        self.assertRedirects(self.client.post(editar, {
            **datos, 'instalaciones': ['Aseos', 'Cocina'], 'otras_anotaciones': 'Porche cubierto',
        }), destino)

        self.client.force_login(self.miembro)
        respuesta = self.client.get(listado)
        self.assertContains(respuesta, lugar.nombre)
        self.assertContains(respuesta, 'Huelva')
        self.assertNotContains(respuesta, 'Camino del Pinar')
        self.assertContains(respuesta, '<li>Cocina</li>', html=True)
        self.assertContains(respuesta, 'Porche cubierto')
        self.assertNotContains(respuesta, 'Duchas')
        self.assertNotContains(respuesta, editar)
        self.assertEqual(respuesta.context['puntos'], [
            {'id': lugar.pk, 'latitud': 37.26, 'longitud': -6.95},
        ])
        self.assertEqual(self.client.post(editar, datos).status_code, 403)

    def test_alta_reservada_a_admin_y_coordenadas_validas(self):
        alta = reverse('campamentos:lugar_nuevo')
        datos = {'nombre': 'Punto inválido', 'latitud': '90.1', 'longitud': '-180.1'}
        self.client.force_login(self.miembro)
        self.assertEqual(self.client.post(alta, datos).status_code, 403)
        self.client.force_login(self.admin)
        respuesta = self.client.post(alta, datos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('latitud', respuesta.context['form'].errors)
        self.assertIn('longitud', respuesta.context['form'].errors)
        self.assertFalse(LugarCampamento.objects.exists())

    def test_solo_admite_provincias_del_catalogo(self):
        self.client.force_login(self.admin)
        url = reverse('campamentos:lugar_nuevo')
        respuesta = self.client.post(url, {
            'nombre': 'Campamento', 'latitud': '37.26', 'longitud': '-6.95',
            'provincia': 'XX',
        })
        self.assertIn('provincia', respuesta.context['form'].errors)
        respuesta = self.client.post(url, {
            'nombre': 'Campamento', 'latitud': '37.26', 'longitud': '-6.95',
            'provincia': '41', 'localidad': '21041',
        })
        self.assertIn('localidad', respuesta.context['form'].errors)
        self.assertFalse(LugarCampamento.objects.exists())
