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
        self.assertContains(inicio, reverse('grupo:encabezados'))
        self.assertContains(inicio, reverse('usuario:roles'))
        rutas = self.client.get(reverse('campamentos:rutas'))
        self.assertEqual(rutas.context['vista_actual'], 'campamentos:rutas')
        self.assertTrue(next(
            seccion['activo'] for seccion in rutas.context['secciones_navegacion']
            if seccion['codigo'] == 'campamentos'
        ))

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
