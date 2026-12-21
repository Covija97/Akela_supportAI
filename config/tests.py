from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.usuario.models import PermisosRol, RolCuenta


class NavegacionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        usuarios = get_user_model().objects
        cls.usuario = usuarios.create_user(username='scout', password='contraseña-de-prueba')
        cls.admin = usuarios.create_superuser(username='admin-akela')
        PermisosRol.objects.create(
            rol=RolCuenta.RESPONSABLE, ver_programaciones=False, ver_objetivos=False,
        )

    def test_inicio_y_menu_muestran_enlaces_segun_el_rol(self):
        self.client.force_login(self.usuario)
        inicio = self.client.get(reverse('home'))
        self.assertContains(inicio, 'id="slogan"')
        self.assertContains(inicio, 'Cada reunión es una oportunidad para crecer')
        self.assertContains(inicio, reverse('planificacion:actividades'))
        self.assertContains(inicio, reverse('campamentos:rutas'))
        self.assertNotContains(inicio, reverse('planificacion:programaciones'))
        self.assertNotContains(inicio, reverse('usuario:roles'))
        self.assertNotContains(inicio, 'href="#"')

        self.client.force_login(self.admin)
        inicio = self.client.get(reverse('home'))
        self.assertContains(inicio, reverse('grupo:grupos'))
        self.assertContains(
            inicio, f'<a class="nav-link" href="{reverse("grupo:grupo")}">Grupo</a>', html=True,
        )
        self.assertContains(inicio, reverse('grupo:encabezados'))
        self.assertNotContains(inicio, 'js/navegacion.js')
        self.assertNotContains(inicio, 'akela-submenu')
        self.assertContains(inicio, reverse('usuario:roles'))
        rutas = self.client.get(reverse('campamentos:rutas'))
        self.assertEqual(rutas.context['vista_actual'], 'campamentos:rutas')
        self.assertTrue(next(
            seccion['activo'] for seccion in rutas.context['secciones_navegacion']
            if seccion['codigo'] == 'campamentos'
        ))

    def test_administracion_agrupa_grupos_y_el_editor_pdf(self):
        from apps.planificacion.models import DisenoPDF

        url = reverse('planificacion:diseno_pdf')
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(url).status_code, 403)

        self.client.force_login(self.admin)
        respuesta = self.client.get(url)
        self.assertContains(respuesta, 'data-editor-pdf')
        self.assertContains(respuesta, 'type="range"', count=4)
        self.assertContains(respuesta, 'data-pdf-pestana=', count=3)
        self.assertContains(respuesta, 'data-pdf-titulo')
        self.assertContains(respuesta, 'js/diseno-pdf.js')
        secciones = {seccion['codigo']: seccion['enlaces'] for seccion in respuesta.context['secciones_navegacion']}
        self.assertEqual([enlace['url'] for enlace in secciones['grupos']], [reverse('grupo:grupo')])
        administracion = {enlace['url'] for enlace in secciones['administracion']}
        self.assertTrue({reverse('grupo:grupos'), reverse('grupo:encabezados'), url} <= administracion)

        datos = {'titulo': 'Salida scout', 'tamano_fuente': 12, 'margen_lateral': 18,
                 'margen_superior': 12, 'alto_encabezado': 30, 'color_tablas': '#F5ECDD'}
        previa = self.client.post(url, {**datos, 'accion': 'previsualizar'})
        self.assertEqual(previa['Content-Type'], 'application/pdf')
        contenido = b''.join(previa.streaming_content)
        self.assertTrue(contenido.startswith(b'%PDF-'))
        self.assertIn(b'/Subtype /Image', contenido)
        self.assertFalse(DisenoPDF.objects.exists())
        self.assertRedirects(self.client.post(url, datos), url)
        self.assertEqual(DisenoPDF.objects.get().titulo, 'Salida scout')

    def test_inicio_de_sesion_recupera_el_destino_interno(self):
        destino = f"{reverse('planificacion:actividades')}?q=juego"
        acceso = self.client.get(destino)
        self.assertEqual(acceso.status_code, 302)
        formulario = self.client.get(acceso.url)
        self.assertContains(formulario, f'name="next" value="{destino}"')
        datos = {'username': self.usuario.username, 'password': 'contraseña-de-prueba'}
        self.assertRedirects(self.client.post(reverse('login'), {**datos, 'next': destino}), destino)

        self.client.logout()
        externo = 'https://example.com/'
        self.assertRedirects(self.client.post(reverse('login'), {**datos, 'next': externo}), reverse('home'))
