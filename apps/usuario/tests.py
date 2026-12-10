from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from apps.grupo.models import grupo, rama

from .models import Perfil, RolCuenta


class GestionUsuariosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        usuarios = get_user_model().objects
        cls.admin = usuarios.create_superuser(username='responsable')
        cls.usuario = usuarios.create_user(username='miembro')
        cls.grupo = grupo.objects.create(nombre='Tropa')
        cls.rama = rama.objects.create(nombre='Tropa', color='#123456')

    def test_listado_muestra_pastillas_de_roles_y_colores_de_grupo(self):
        grupo_claro = grupo.objects.create(nombre='Luz', color_principal='#FFFF00')
        self.grupo.color_principal = '#222222'
        self.grupo.save(update_fields=['color_principal'])
        Perfil.objects.create(user=self.admin, grupo=grupo_claro, rol=RolCuenta.ADMIN)
        usuarios = get_user_model().objects
        for rol in RolCuenta:
            if rol != RolCuenta.ADMIN:
                Perfil.objects.create(
                    user=usuarios.create_user(username=f'cuenta-{rol.value}'),
                    grupo=self.grupo,
                    rol=rol,
                )

        self.client.force_login(self.admin)
        listado = self.client.get(reverse('usuario:usuarios'))
        self.assertContains(listado, 'pastilla-usuario text-bg-primary">Admin')
        for rol in RolCuenta:
            if rol != RolCuenta.ADMIN:
                self.assertContains(listado, f'pastilla-usuario rol-{rol.value}">{rol.label}')
        self.assertContains(listado, 'background-color: #FFFF00; color: #000000">Luz')
        self.assertContains(listado, 'background-color: #222222; color: #FFFFFF">Tropa')

    def test_solo_muestra_usuarios_a_quien_puede_ver_el_listado(self):
        listado = reverse('admin:auth_user_changelist')
        gestion = reverse('usuario:usuarios')
        self.client.force_login(self.usuario)
        self.assertNotContains(self.client.get(reverse('home')), gestion)
        self.assertEqual(self.client.get(gestion).status_code, 403)
        editar = reverse('usuario:usuario_editar', args=[self.admin.pk])
        self.assertEqual(self.client.post(editar, {'rol': RolCuenta.RESPONSABLE}).status_code, 403)
        self.assertRedirects(
            self.client.get(listado),
            f"{reverse('admin:login')}?next={listado}",
            fetch_redirect_response=False,
        )
        editar_perfil = reverse('usuario:perfil_editar')
        self.assertEqual(self.client.post(editar_perfil, {'first_name': 'Cambio'}).status_code, 403)
        self.usuario.is_staff = True
        self.usuario.save(update_fields=['is_staff'])
        self.usuario.user_permissions.add(Permission.objects.get(codename='change_user'))
        self.assertNotContains(self.client.get(reverse('home')), gestion)
        self.assertEqual(self.client.get(listado).status_code, 403)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('home')), gestion)
        self.assertContains(self.client.get(listado), self.usuario.username)

    def test_alta_edicion_y_borrado_desde_administracion(self):
        self.client.force_login(self.admin)
        usuarios = get_user_model().objects
        password = 'Prueba-laguna-5632'
        datos = {
            'username': 'nueva-cuenta',
            'usable_password': 'true',
            'password1': password,
            'password2': password,
            'rol': RolCuenta.RESPONSABLE,
            '_save': '1',
        }
        url_alta = reverse('admin:auth_user_add')
        sin_grupo = self.client.post(url_alta, datos)
        self.assertEqual(sin_grupo.status_code, 200)
        self.assertFalse(usuarios.filter(username='nueva-cuenta').exists())
        alta = self.client.post(url_alta, {
            **datos,
            'grupo': self.grupo.pk,
            'rama': self.rama.pk,
        })
        self.assertEqual(alta.status_code, 302)
        nueva = usuarios.get(username='nueva-cuenta')
        self.assertTrue(nueva.check_password(password))
        self.assertEqual(nueva.perfil.grupo, self.grupo)
        self.assertFalse(nueva.is_superuser)

        edicion = self.client.post(reverse('admin:auth_user_change', args=[nueva.pk]), {
            'username': nueva.username,
            'first_name': 'Mar',
            'email': 'mar@example.com',
            'is_active': 'on',
            'rol': 'admin',
            'date_joined_0': nueva.date_joined.date().isoformat(),
            'date_joined_1': nueva.date_joined.strftime('%H:%M:%S'),
            '_save': '1',
        })
        self.assertEqual(edicion.status_code, 302)
        nueva.refresh_from_db()
        self.assertEqual(nueva.first_name, 'Mar')
        self.assertEqual(nueva.email, 'mar@example.com')
        self.assertTrue(nueva.is_superuser)
        self.assertTrue(nueva.is_staff)
        self.assertIsNone(nueva.perfil.grupo_id)
        self.assertIsNone(nueva.perfil.rama_id)

        borrar = reverse('admin:auth_user_delete', args=[nueva.pk])
        self.assertContains(self.client.get(borrar), nueva.username)
        self.assertTrue(usuarios.filter(pk=nueva.pk).exists())
        self.assertEqual(self.client.post(borrar, {'post': 'yes'}).status_code, 302)
        self.assertFalse(usuarios.filter(pk=nueva.pk).exists())

    def test_salir_requiere_post(self):
        self.client.force_login(self.usuario)
        salir = reverse('logout')
        self.assertEqual(self.client.get(salir).status_code, 405)
        self.assertRedirects(self.client.post(salir), reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_gestion_de_cuentas_desde_akela(self):
        self.client.force_login(self.admin)
        usuarios = get_user_model().objects
        lista = reverse('usuario:usuarios')
        password = 'Prueba-laguna-5632'
        datos = {
            'username': 'cuenta-akela',
            'first_name': 'Mar',
            'rol': RolCuenta.JEFE_GRUPO,
            'grupo': self.grupo.pk,
            'rama': self.rama.pk,
        }
        self.assertRedirects(self.client.post(reverse('usuario:usuario_nuevo'), {
            **datos, 'password1': password, 'password2': password,
        }), lista)
        cuenta = usuarios.get(username=datos['username'])
        self.assertEqual(cuenta.perfil.grupo, self.grupo)
        self.assertEqual(cuenta.perfil.rol, RolCuenta.JEFE_GRUPO)
        self.assertEqual(cuenta.perfil.rama, self.rama)
        self.assertTrue(cuenta.check_password(password))
        edicion = reverse('usuario:usuario_editar', args=[cuenta.pk])
        resultados = self.client.get(lista, {'q': 'Mar'})
        self.assertContains(resultados, edicion)
        self.assertNotContains(resultados, self.usuario.username)
        formulario = self.client.get(edicion)
        self.assertContains(formulario, 'Datos de la cuenta')
        self.assertContains(formulario, 'Nombre de usuario')
        self.assertContains(formulario, 'Apellidos')
        self.assertContains(formulario, 'Desmarca esta opción')
        formulario_invalido = self.client.post(edicion, {**datos, 'email': 'no-es-un-correo'})
        self.assertContains(formulario_invalido, 'Introduzca una dirección de correo electrónico válida.')
        self.assertRedirects(self.client.post(edicion, {
            **datos, 'first_name': 'Marina', 'rol': 'admin', 'is_active': 'on',
        }), lista)
        cuenta.refresh_from_db()
        self.assertEqual(cuenta.first_name, 'Marina')
        self.assertTrue(cuenta.is_superuser)

        cambiar_clave = reverse('usuario:usuario_clave', args=[cuenta.pk])
        nueva_clave = 'Prueba-bosque-8963'
        self.assertRedirects(self.client.post(cambiar_clave, {
            'new_password1': nueva_clave, 'new_password2': nueva_clave,
        }), edicion)
        cuenta.refresh_from_db()
        self.assertTrue(cuenta.check_password(nueva_clave))

        eliminar = reverse('usuario:usuario_eliminar', args=[cuenta.pk])
        self.assertContains(self.client.get(eliminar), cuenta.username)
        self.assertTrue(usuarios.filter(pk=cuenta.pk).exists())
        self.assertRedirects(self.client.post(eliminar), lista)
        self.assertFalse(usuarios.filter(pk=cuenta.pk).exists())

    def test_administrador_conserva_su_acceso_al_editar_su_cuenta(self):
        self.client.force_login(self.admin)
        edicion = reverse('usuario:usuario_editar', args=[self.admin.pk])
        self.assertRedirects(self.client.post(edicion, {
            'username': self.admin.username,
            'rol': RolCuenta.RESPONSABLE,
        }), reverse('usuario:usuarios'))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_superuser)
        self.assertTrue(self.admin.is_active)
        self.assertIsNone(self.admin.perfil.grupo_id)
        self.assertIsNone(self.admin.perfil.rama_id)
        admin_edicion = reverse('admin:auth_user_change', args=[self.admin.pk])
        self.assertRedirects(self.client.post(admin_edicion, {
            'username': self.admin.username,
            'rol': RolCuenta.JEFE_GRUPO,
            'date_joined_0': self.admin.date_joined.date().isoformat(),
            'date_joined_1': self.admin.date_joined.strftime('%H:%M:%S'),
            '_save': '1',
        }), reverse('admin:auth_user_changelist'))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_superuser)
        self.assertEqual(self.admin.perfil.rol, RolCuenta.ADMIN)
        eliminar = reverse('usuario:usuario_eliminar', args=[self.admin.pk])
        self.assertEqual(self.client.post(eliminar).status_code, 403)

    def test_solo_admin_puede_crearse_sin_grupo_ni_rama(self):
        self.client.force_login(self.admin)
        nuevo = reverse('usuario:usuario_nuevo')
        datos = {
            'username': 'nueva-cuenta',
            'password1': 'Prueba-laguna-5632',
            'password2': 'Prueba-laguna-5632',
        }
        for rol in RolCuenta:
            if rol == RolCuenta.ADMIN:
                continue
            with self.subTest(rol=rol):
                respuesta = self.client.post(nuevo, {**datos, 'rol': rol})
                self.assertIn('grupo', respuesta.context['form'].errors)
                self.assertIn('rama', respuesta.context['form'].errors)
        self.assertRedirects(
            self.client.post(nuevo, {**datos, 'rol': RolCuenta.ADMIN}),
            reverse('usuario:usuarios'),
        )
        cuenta = get_user_model().objects.get(username=datos['username'])
        self.assertTrue(cuenta.is_superuser)
        self.assertEqual(cuenta.perfil.rol, RolCuenta.ADMIN)
        self.assertIsNone(cuenta.perfil.grupo_id)
        self.assertIsNone(cuenta.perfil.rama_id)
