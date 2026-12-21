import json
from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.grupo.models import Encabezado, grupo, rama
from apps.usuario.models import AlcanceProgramaciones, Perfil, PermisosRol, RolCuenta

from .models import ComentarioActividad, actividad, objetivo, programacion


class ProgramacionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.grupo = grupo.objects.create(nombre='Grupo propio')
        cls.otro_grupo = grupo.objects.create(nombre='Otro grupo')
        cls.rama = rama.objects.create(nombre='Tropa', color='#123456')
        cls.usuario = get_user_model().objects.create_user(username='responsable')
        Perfil.objects.create(user=cls.usuario, grupo=cls.grupo, rama=cls.rama)

    def setUp(self):
        self.client.force_login(self.usuario)
        self.nueva_url = reverse('planificacion:programacion_nueva')
        self.lista_url = reverse('planificacion:programaciones')
        self.datos = {
            'fecha_hora': '2026-12-12T10:00',
            'grupo': self.grupo.pk,
            'rama': self.rama.pk,
            'lugar': 'Local',
            'n_educandos': 12,
            'actividades-TOTAL_FORMS': 2,
            'actividades-INITIAL_FORMS': 0,
            'actividades-0-orden': 1,
            'actividades-0-nombre': 'Bienvenida',
            'actividades-0-duracion': '00:15:00',
            'actividades-1-orden': 2,
            'actividades-1-nombre': 'Juego',
            'actividades-1-duracion': '00:30:00',
        }

    def test_crea_programacion_con_dos_actividades(self):
        response = self.client.get(self.nueva_url)
        self.assertContains(response, 'name="actividades-TOTAL_FORMS"', count=1)
        self.assertRedirects(self.client.post(self.nueva_url, self.datos), self.lista_url)
        nueva = programacion.objects.get()
        tabla = self.client.get(self.lista_url, {'q': self.datos['lugar']})
        self.assertContains(tabla, 'gestion-tabla')
        detalle = reverse('planificacion:programacion_detalle', args=[nueva.pk])
        editar = reverse('planificacion:programacion_editar', args=[nueva.pk])
        self.assertContains(tabla, detalle)
        self.assertNotContains(tabla, editar)
        self.assertContains(self.client.get(detalle), editar)
        self.assertNotContains(
            self.client.get(self.lista_url, {'q': 'lugar inexistente'}),
            detalle,
        )
        self.assertQuerySetEqual(
            nueva.actividades.values_list('nombre', flat=True), ['Bienvenida', 'Juego']
        )

    def test_calendario_muestra_los_dias_y_la_aprobacion_segun_permisos(self):
        self.assertRedirects(self.client.post(self.nueva_url, {
            **self.datos, 'dias_adicionales': json.dumps(['2027-01-02T11:30']),
        }), self.lista_url)
        registro = programacion.objects.get()
        programacion.objects.create(
            fecha_hora=registro.fecha_hora, grupo=self.otro_grupo,
            rama=self.rama, lugar='Local ajeno', n_educandos=4, aprobada=True,
        )
        calendario = reverse('planificacion:calendario')
        detalle = reverse('planificacion:programacion_detalle', args=[registro.pk])
        aprobar = reverse('planificacion:programacion_aprobar', args=[registro.pk])
        diciembre = self.client.get(calendario, {'mes': '2026-12'})
        self.assertContains(diciembre, detalle)
        self.assertNotContains(diciembre, 'Local ajeno')
        self.assertNotContains(diciembre, 'calendario-programacion-aprobada')
        self.assertEqual(self.client.post(aprobar, {'aprobada': '1'}).status_code, 403)

        admin = get_user_model().objects.create_superuser(username='admin-calendario')
        self.client.force_login(admin)
        self.assertRedirects(self.client.post(aprobar, {'aprobada': '1'}), detalle)

        self.client.force_login(self.usuario)
        enero = self.client.get(calendario, {'mes': '2027-01'})
        self.assertContains(enero, detalle)
        self.assertContains(enero, '11:30')
        self.assertContains(enero, 'Grupo propio · Tropa</span>', count=1)
        self.assertContains(enero, 'style="--calendario-color-rama: #123456"', count=1)
        self.assertNotContains(enero, 'Local · Grupo propio · Tropa')
        self.assertContains(enero, '<span class="calendario-programacion-aprobada" aria-hidden="true">✓</span>',
                            count=1, html=True)

    def test_comentarios_por_actividad_respetan_el_permiso_y_el_ambito(self):
        self.assertRedirects(self.client.post(self.nueva_url, self.datos), self.lista_url)
        principal = programacion.objects.get()
        primera, segunda = principal.actividades.all()
        otra = programacion.objects.create(
            fecha_hora=principal.fecha_hora, grupo=self.otro_grupo, rama=self.rama,
            lugar='Otro local', n_educandos=10,
        )
        ajena = otra.actividades.create(orden=1, nombre='Actividad ajena')
        detalle = reverse('planificacion:programacion_detalle', args=[principal.pk])
        publicar = reverse('planificacion:actividad_comentar', args=[principal.pk, primera.pk])
        rol = reverse('usuario:roles_editar', args=[RolCuenta.RESPONSABLE])
        self.assertContains(self.client.get(self.lista_url), detalle)
        self.assertContains(self.client.get(self.lista_url), '>Ver programación</a>')
        self.assertNotContains(self.client.get(detalle), 'Publicar comentario')
        self.assertEqual(self.client.post(publicar, {'texto': 'Sin permiso'}).status_code, 403)

        admin = get_user_model().objects.create_superuser(username='admin-comentarios')
        self.client.force_login(admin)
        self.assertContains(self.client.get(rol), 'Comentar actividades de programaciones')
        permisos = {'ver_programaciones': 'on', 'alcance_programaciones': AlcanceProgramaciones.RAMA}
        self.assertRedirects(self.client.post(rol, {**permisos, 'comentar_programaciones': 'on'}), rol)

        self.client.force_login(self.usuario)
        pagina = self.client.get(detalle)
        self.assertContains(pagina, 'Publicar comentario', count=2)
        self.assertNotContains(pagina, 'Editar programación')
        self.assertContains(pagina, '<time datetime="2026-12-12T10:00">10:00</time>', html=True)
        self.assertContains(pagina, '<time datetime="2026-12-12T10:15">10:15</time>', html=True)
        self.assertEqual(self.client.post(publicar, {'texto': '  '}).status_code, 200)
        self.assertFalse(ComentarioActividad.objects.exists())
        for programacion_pk in (principal.pk, otra.pk):
            url_ajena = reverse('planificacion:actividad_comentar', args=[programacion_pk, ajena.pk])
            self.assertEqual(self.client.post(url_ajena, {'texto': 'Fuera de ámbito'}).status_code, 404)

        self.assertRedirects(self.client.post(publicar, {'texto': '  Revisar <materiales>  '}),
                             f'{detalle}#actividad-{primera.pk}')
        comentario = ComentarioActividad.objects.get()
        self.assertEqual(comentario.actividad, primera)
        self.assertEqual(comentario.autor, self.usuario)
        self.assertEqual(comentario.texto, 'Revisar <materiales>')
        self.assertFalse(segunda.comentarios.exists())

        self.client.force_login(admin)
        self.assertRedirects(self.client.post(rol, permisos), rol)
        self.client.force_login(self.usuario)
        pagina = self.client.get(detalle)
        self.assertContains(pagina, 'Revisar &lt;materiales&gt;')
        self.assertNotContains(pagina, 'Publicar comentario')
        self.assertEqual(self.client.post(publicar, {'texto': 'Permiso retirado'}).status_code, 403)

    def test_panel_de_comentarios_del_editor_carga_y_publica_sin_redireccionar(self):
        self.client.post(self.nueva_url, self.datos)
        principal = programacion.objects.get()
        primera = principal.actividades.first()
        editar = reverse('planificacion:programacion_editar', args=[principal.pk])
        publicar = reverse('planificacion:actividad_comentar', args=[principal.pk, primera.pk])
        PermisosRol.objects.create(rol=RolCuenta.RESPONSABLE, comentar_programaciones=True)

        editor = self.client.get(editar)
        self.assertContains(editor, f'data-ver-comentarios="{publicar}"')
        self.assertContains(editor, 'id="panel-comentarios-programacion"')
        self.assertNotContains(editor, 'Comentarios (nueva pestaña)')
        panel = self.client.get(publicar)
        self.assertContains(panel, 'data-contenido-comentarios')
        self.assertContains(panel, primera.nombre)
        self.assertContains(panel, 'Publicar comentario')
        self.assertNotContains(panel, 'Guardar cambios')

        invalido = self.client.post(f'{publicar}?panel=1', {'texto': '  '})
        self.assertContains(invalido, 'data-contenido-comentarios', status_code=422)
        self.assertFalse(primera.comentarios.exists())
        respuesta = self.client.post(f'{publicar}?panel=1', {'texto': 'Preparar el material'})
        self.assertContains(respuesta, 'Comentario publicado.')
        self.assertContains(respuesta, 'Preparar el material')
        self.assertEqual(primera.comentarios.get().autor, self.usuario)

    def test_solo_quien_puede_comentar_puede_marcar_un_comentario_como_corregido(self):
        self.client.post(self.nueva_url, self.datos)
        principal = programacion.objects.get()
        primera, segunda = principal.actividades.all()
        comentario = primera.comentarios.create(autor=self.usuario, texto='Falta indicar el material')
        segundo_comentario = primera.comentarios.create(autor=self.usuario, texto='Revisar el horario')
        detalle = reverse('planificacion:programacion_detalle', args=[principal.pk])
        resolver = reverse('planificacion:comentario_corregir', args=[principal.pk, primera.pk, comentario.pk])
        resolver_otra_actividad = reverse('planificacion:comentario_corregir', args=[principal.pk, segunda.pk, comentario.pk])
        panel = reverse('planificacion:actividad_comentar', args=[principal.pk, primera.pk])
        editar = reverse('planificacion:programacion_editar', args=[principal.pk])
        permisos = PermisosRol.objects.create(
            rol=RolCuenta.RESPONSABLE, ver_programaciones=True, editar_programaciones=True,
        )

        respuesta = self.client.get(detalle)
        self.assertContains(respuesta, comentario.texto)
        self.assertNotContains(respuesta, resolver)
        self.assertNotContains(self.client.get(panel), resolver)
        self.assertContains(self.client.get(editar), '2 pendientes')
        self.assertEqual(self.client.post(resolver).status_code, 403)

        permisos.editar_programaciones = False
        permisos.comentar_programaciones = True
        permisos.save(update_fields=['editar_programaciones', 'comentar_programaciones'])
        self.assertContains(self.client.get(detalle), resolver)
        self.assertContains(self.client.get(panel), resolver)
        self.assertEqual(self.client.get(editar).status_code, 403)
        self.assertEqual(self.client.get(resolver).status_code, 405)
        self.assertEqual(self.client.post(resolver_otra_actividad).status_code, 404)
        comentario.refresh_from_db()
        self.assertIsNone(comentario.corregido_en)

        respuesta = self.client.post(f'{resolver}?panel=1')
        self.assertContains(respuesta, 'Comentario marcado como corregido.')
        self.assertNotContains(respuesta, comentario.texto)
        self.assertContains(respuesta, segundo_comentario.texto)
        self.assertContains(respuesta, 'data-total-pendientes="1"')
        comentario.refresh_from_db()
        self.assertIsNotNone(comentario.corregido_en)
        self.assertRedirects(self.client.post(resolver), f'{detalle}#actividad-{primera.pk}')
        self.assertNotContains(self.client.get(detalle), comentario.texto)

    def test_edita_una_actividad_y_conserva_la_otra(self):
        self.client.post(self.nueva_url, self.datos)
        existente = programacion.objects.get()
        primera, segunda = existente.actividades.all()
        url = reverse('planificacion:programacion_editar', args=[existente.pk])
        edicion = self.client.get(url)
        self.assertContains(edicion, 'documento-contenedor')
        self.assertContains(edicion, 'Bienvenida')
        self.assertContains(edicion, 'Añadir actividad')
        self.datos.update({
            'lugar': 'Patio',
            'actividades-INITIAL_FORMS': 2,
            'actividades-0-id': primera.pk,
            'actividades-0-nombre': 'Apertura',
            'actividades-1-id': segunda.pk,
        })
        self.assertRedirects(self.client.post(url, self.datos), self.lista_url)
        existente.refresh_from_db()
        primera.refresh_from_db()
        self.assertEqual(existente.lugar, 'Patio')
        self.assertEqual(primera.nombre, 'Apertura')
        self.assertTrue(existente.actividades.filter(pk=segunda.pk, nombre='Juego').exists())

    def test_pdf_permite_ver_y_descargar_dentro_del_ambito_de_lectura(self):
        self.client.post(self.nueva_url, {
            **self.datos,
            'dias_adicionales': json.dumps(['2026-12-13T09:30']),
            'responsables_asistentes': 'Ana',
            'actividades-0-description': 'Explicar las reglas',
            'actividades-0-materiales': 'Cuerda',
            'actividades-1-dia': '1',
        })
        existente = programacion.objects.get()
        existente.actividades.first().comentarios.create(autor=self.usuario, texto='Comentario interno')
        PermisosRol.objects.create(rol=RolCuenta.RESPONSABLE, editar_programaciones=False)
        detalle = reverse('planificacion:programacion_detalle', args=[existente.pk])
        descargar = reverse('planificacion:programacion_pdf', args=[existente.pk])
        vista_previa = reverse('planificacion:programacion_pdf_vista_previa', args=[existente.pk])

        detalle_html = self.client.get(detalle)
        self.assertNotContains(detalle_html, f'href="{descargar}"')
        self.assertNotContains(detalle_html, 'Descargar PDF')
        self.assertContains(detalle_html, vista_previa)
        self.assertContains(detalle_html, 'Ver PDF')
        respuesta = self.client.get(descargar)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'application/pdf')
        self.assertEqual(
            respuesta['Content-Disposition'], 'attachment; filename="programacion-grupo-propio-2026-12-12.pdf"',
        )
        self.assertTrue(b''.join(respuesta.streaming_content).startswith(b'%PDF-'))
        previa = self.client.get(vista_previa)
        self.assertEqual(previa['Content-Type'], 'application/pdf')
        self.assertEqual(
            previa['Content-Disposition'], 'inline; filename="programacion-grupo-propio-2026-12-12.pdf"',
        )
        self.assertTrue(b''.join(previa.streaming_content).startswith(b'%PDF-'))
        self.assertEqual(self.client.post(descargar).status_code, 405)

        existente.grupo = self.otro_grupo
        existente.save(update_fields=['grupo'])
        self.assertEqual(self.client.get(descargar).status_code, 404)
        self.assertEqual(self.client.get(vista_previa).status_code, 404)

    def test_encabezado_del_grupo_aparece_solo_en_el_pdf(self):
        nuevo = reverse('grupo:encabezado_nuevo')
        self.assertEqual(self.client.post(nuevo).status_code, 403)
        self.client.post(self.nueva_url, self.datos)
        programada = programacion.objects.get()
        admin = get_user_model().objects.create_superuser(username='admin-encabezado')
        self.client.force_login(admin)
        self.assertContains(self.client.get(nuevo), 'Añadir logo')

        with TemporaryDirectory() as directorio, self.settings(MEDIA_ROOT=directorio):
            imagen = BytesIO()
            Image.new('RGB', (12, 8), 'navy').save(imagen, format='PNG')
            datos = {
                'nombre': 'Encabezado scout',
                'logos-TOTAL_FORMS': '2', 'logos-INITIAL_FORMS': '0',
                'logos-0-imagen': SimpleUploadedFile('grupo.png', imagen.getvalue(), content_type='image/png'),
                'logos-0-descripcion': 'Logo del grupo', 'logos-0-ORDER': '2',
                'logos-1-imagen': SimpleUploadedFile('asociacion.png', imagen.getvalue(), content_type='image/png'),
                'logos-1-descripcion': 'Logo de la asociación', 'logos-1-ORDER': '1',
            }
            self.assertRedirects(self.client.post(nuevo, datos), reverse('grupo:encabezados'))
            encabezado = Encabezado.objects.get()
            primero, segundo = encabezado.logos.all()
            self.assertEqual(primero.descripcion, 'Logo de la asociación')
            editar_grupo = reverse('grupo:grupo_editar', args=[self.grupo.pk])
            self.assertRedirects(self.client.post(editar_grupo, {
                'nombre': self.grupo.nombre, 'encabezado': encabezado.pk,
            }), reverse('grupo:grupos'))

            self.client.force_login(self.usuario)
            detalle = self.client.get(reverse('planificacion:programacion_detalle', args=[programada.pk]))
            url_logo = reverse('grupo:encabezado_logo', args=[primero.pk])
            self.assertNotContains(detalle, url_logo)
            self.assertNotContains(detalle, reverse('grupo:encabezado_logo', args=[segundo.pk]))
            respuesta_logo = self.client.get(url_logo)
            self.assertEqual(b''.join(respuesta_logo.streaming_content), imagen.getvalue())
            pdf = self.client.get(reverse('planificacion:programacion_pdf_vista_previa', args=[programada.pk]))
            self.assertIn(b'/Subtype /Image', b''.join(pdf.streaming_content))

            self.client.force_login(admin)
            editar = reverse('grupo:encabezado_editar', args=[encabezado.pk])
            self.assertRedirects(self.client.post(editar, {
                'nombre': encabezado.nombre,
                'logos-TOTAL_FORMS': '2', 'logos-INITIAL_FORMS': '2',
                'logos-0-id': primero.pk, 'logos-0-DELETE': 'on',
                'logos-1-id': segundo.pk, 'logos-1-descripcion': segundo.descripcion, 'logos-1-ORDER': '1',
            }), reverse('grupo:encabezados'))
            self.assertEqual(list(encabezado.logos.values_list('pk', flat=True)), [segundo.pk])

    def test_actividad_invalida_no_guarda_la_programacion(self):
        self.datos['actividades-1-duracion'] = 'inválida'
        response = self.client.post(self.nueva_url, self.datos)
        self.assertEqual(response.status_code, 200)
        self.assertIn('duracion', response.context['formset'].forms[1].errors)
        self.assertFalse(programacion.objects.exists())

    def test_vista_documento_crea_edita_y_mantiene_el_formato_si_hay_errores(self):
        self.grupo.imagen = 'static/imagenes/logosGrupos/logojeyma.png'
        self.grupo.save(update_fields=['imagen'])
        nueva = self.nueva_url
        prueba = self.client.get(nueva)
        self.assertNotContains(prueba, 'Probar vista documento')
        self.assertContains(prueba, 'documento-tabla')
        self.assertContains(prueba, 'data-logo="/static/imagenes/logosGrupos/logojeyma.png"')
        self.assertContains(prueba, f'data-color="{self.rama.color}"')
        self.assertContains(prueba, '/static/js/programacion-documento.js')
        self.assertContains(prueba, 'data-hora-actividad')
        self.assertContains(prueba, 'Responsables asistentes')
        self.assertContains(prueba, 'data-eliminar-actividad')
        self.assertContains(prueba, 'name="actividades-0-DELETE"')
        html = prueba.content.decode()
        self.assertLess(html.index('scope="col">Inicio'), html.index('scope="col">Duración'))
        self.assertLess(html.index('scope="col">Duración'), html.index('scope="col">Actividad'))
        self.assertContains(prueba, 'name="actividades-0-encargado"')
        self.assertNotContains(prueba, 'name="actividades-0-orden"')
        self.assertContains(prueba, 'name="actividades-TOTAL_FORMS"', count=1)
        self.assertContains(prueba, 'name="actividades-__prefix__-nombre"')
        desarrollo = 'Preparar la actividad. ' * 14
        self.assertRedirects(self.client.post(nueva, {
            **self.datos,
            'actividades-0-orden': 90,
            'actividades-1-orden': 10,
            'actividades-0-description': desarrollo,
            'actividades-0-materiales': 'Cuerda y pañuelos',
            'actividades-0-encargado': 'Equipo de rama',
            'responsables_asistentes': 'Equipo de rama\n   Ana\nana\n',
        }), self.lista_url)
        guardada = programacion.objects.get()
        primera, segunda = guardada.actividades.all()
        self.assertEqual((primera.orden, segunda.orden), (1, 2))
        self.assertEqual(primera.nombre, 'Bienvenida')
        self.assertEqual(primera.description, desarrollo.strip())
        self.assertEqual(primera.materiales, 'Cuerda y pañuelos')
        self.assertEqual(primera.encargado, 'Equipo de rama')
        self.assertEqual(guardada.responsables_asistentes, ['Equipo de rama', 'Ana'])
        editar = reverse('planificacion:programacion_editar', args=[guardada.pk])
        self.assertContains(self.client.get(editar), 'Bienvenida')
        self.assertContains(self.client.get(f'{editar}?vista=documento'), 'documento-tabla')
        datos = {
            **self.datos,
            'lugar': 'Patio',
            'actividades-INITIAL_FORMS': 2,
            'actividades-0-id': primera.pk,
            'actividades-1-id': segunda.pk,
            'actividades-0-description': primera.description,
            'actividades-0-materiales': primera.materiales,
            'actividades-0-encargado': primera.encargado,
            'responsables_asistentes': 'Equipo de rama\nAna',
        }
        invalida = self.client.post(editar, {**datos, 'actividades-0-duracion': 'inválida'})
        self.assertContains(invalida, 'documento-tabla')
        self.assertIn('duracion', invalida.context['formset'].forms[0].errors)
        self.assertRedirects(self.client.post(editar, datos), self.lista_url)
        guardada.refresh_from_db()
        self.assertEqual(guardada.lugar, 'Patio')
        self.assertEqual(guardada.actividades.count(), 2)
        self.assertRedirects(self.client.post(editar, {
            **datos, 'actividades-0-DELETE': 'on',
            'actividades-TOTAL_FORMS': 3, 'actividades-2-duracion': '01:00:00',
        }), self.lista_url)
        restante = guardada.actividades.get()
        self.assertEqual((restante.pk, restante.orden), (segunda.pk, 1))

    def test_vista_documento_solo_asigna_responsables_de_la_lista(self):
        url = self.nueva_url
        datos = {**self.datos, 'responsables_asistentes': 'Ana\nLeandro'}
        invalida = self.client.post(url, {**datos, 'actividades-0-encargado': 'Fuera de la lista'})
        self.assertContains(invalida, 'Elige un encargado de la lista')
        self.assertFalse(programacion.objects.exists())

        self.assertRedirects(self.client.post(url, {
            **datos, 'actividades-0-encargado': 'Ana',
        }), self.lista_url)
        guardada = programacion.objects.get()
        primera, segunda = guardada.actividades.all()
        editar = reverse('planificacion:programacion_editar', args=[guardada.pk])
        self.assertContains(self.client.get(editar), '<option value="Ana" selected>Ana</option>', html=True)
        respuesta = self.client.post(editar, {
            **datos,
            'responsables_asistentes': 'Leandro',
            'actividades-INITIAL_FORMS': 2,
            'actividades-0-id': primera.pk,
            'actividades-1-id': segunda.pk,
            'actividades-0-encargado': 'Ana',
        })
        self.assertContains(respuesta, 'Elige un encargado de la lista')
        guardada.refresh_from_db()
        self.assertEqual(guardada.responsables_asistentes, ['Ana', 'Leandro'])

    def test_catalogo_de_programacion_respeta_el_permiso_de_ver_actividades(self):
        actividad.objects.create(
            nombre='Ruta del pinar',
            descripcion='Recorrido circular',
            materiales='Mapa y brújula',
            duracion=timedelta(minutes=45),
        )
        formulario = self.client.get(self.nueva_url)
        buscar = reverse('planificacion:buscar_actividades')
        self.assertContains(formulario, 'Buscar en Actividades')
        self.assertNotContains(formulario, 'Ruta del pinar')
        resultado = self.client.get(buscar, {'q': 'CIRCULAR'}).json()
        self.assertEqual(len(resultado['actividades']), 1)
        self.assertEqual(resultado['actividades'][0]['nombre'], 'Ruta del pinar')
        self.assertEqual(resultado['actividades'][0]['duracion'], '00:45:00')
        self.assertEqual(resultado['actividades'][0]['materiales'], 'Mapa y brújula')

        PermisosRol.objects.create(rol=RolCuenta.RESPONSABLE, ver_actividades=False)
        formulario = self.client.get(self.nueva_url)
        self.assertContains(formulario, 'Añadir actividad')
        self.assertNotContains(formulario, 'Buscar en Actividades')
        self.assertEqual(self.client.get(buscar, {'q': 'pinar'}).status_code, 403)

    def test_crear_y_editar_los_materiales_de_una_actividad_del_catalogo(self):
        listado = reverse('planificacion:actividades')
        alta = reverse('planificacion:actividad_nueva')
        vinculado = objetivo.objects.create(nombre='Conocer el entorno')
        datos = {
            'nombre': 'Orientación', 'descripcion': 'Ruta corta', 'duracion': '00:45:00',
            'objetivo': [vinculado.pk],
        }
        self.assertContains(self.client.get(alta), 'name="materiales"')
        self.assertRedirects(self.client.post(alta, {
            **datos, 'materiales': 'Mapa\nBrújula',
        }), listado)
        guardada = actividad.objects.get()
        self.assertEqual(guardada.materiales, 'Mapa\nBrújula')
        self.assertEqual(guardada.objetivo.get(), vinculado)
        editar = reverse('planificacion:actividad_editar', args=[guardada.pk])
        self.assertContains(self.client.get(editar), 'Brújula')
        self.assertRedirects(self.client.post(editar, {**datos, 'materiales': ''}), listado)
        guardada.refresh_from_db()
        self.assertEqual(guardada.materiales, '')
        self.assertEqual(guardada.objetivo.get(), vinculado)

    def test_busqueda_de_catalogo_pagina_los_resultados(self):
        actividad.objects.bulk_create(
            actividad(nombre=f'Juego {numero:02}', descripcion='En equipo')
            for numero in range(11)
        )
        buscar = reverse('planificacion:buscar_actividades')
        self.assertEqual(self.client.get(buscar).json()['actividades'], [])
        primera = self.client.get(buscar, {'q': 'juego'}).json()
        self.assertEqual(len(primera['actividades']), 10)
        self.assertEqual(primera['siguiente'], 2)
        segunda = self.client.get(buscar, {'q': 'juego', 'page': primera['siguiente']}).json()
        self.assertEqual([fila['nombre'] for fila in segunda['actividades']], ['Juego 10'])
        self.assertIsNone(segunda['siguiente'])

    def test_vista_documento_guarda_varios_dias_y_sus_actividades(self):
        url = self.nueva_url
        dias = ['2026-12-13T09:30', '2026-12-14T08:30']
        datos = {
            **self.datos,
            'dias_adicionales': json.dumps(dias),
            'actividades-0-dia': '0',
            'actividades-1-dia': '1',
            'actividades-TOTAL_FORMS': 3,
            'actividades-2-dia': '1',
            'actividades-2-duracion': '01:00:00',
        }
        fuera_de_dia = self.client.post(url, {**datos, 'actividades-1-dia': 8})
        self.assertContains(fuera_de_dia, 'Selecciona un día disponible')
        self.assertFalse(programacion.objects.exists())

        repetidos = self.client.post(url, {**datos, 'dias_adicionales': json.dumps([dias[0], dias[0]])})
        self.assertContains(repetidos, 'Los días deben tener fechas distintas')
        self.assertFalse(programacion.objects.exists())

        self.assertRedirects(self.client.post(url, datos), self.lista_url)
        guardada = programacion.objects.get()
        self.assertEqual(guardada.dias_adicionales, dias)
        self.assertEqual(list(guardada.actividades.values_list('dia', 'orden', 'nombre')), [
            (0, 1, 'Bienvenida'), (1, 1, 'Juego'),
        ])
        detalle = self.client.get(reverse('planificacion:programacion_detalle', args=[guardada.pk]))
        self.assertContains(detalle, 'Día 2 · domingo 13 de diciembre')
        self.assertContains(detalle, '<time datetime="2026-12-13T09:30">09:30</time>', html=True)
        self.assertContains(detalle, 'No hay actividades guardadas para este día.', count=1)
        editar = reverse('planificacion:programacion_editar', args=[guardada.pk])
        documento = self.client.get(editar)
        self.assertContains(documento, '<h3 class="h6 mb-0" data-titulo-dia>Día 3</h3>', html=True)
        self.assertContains(documento, 'value="2026-12-13T09:30"')
        html = documento.content.decode()
        self.assertLess(html.index('documento-datos-titulo'), html.index('name="responsables_asistentes"'))
        self.assertLess(html.index('name="responsables_asistentes"'), html.index('documento-actividades-titulo'))
        self.assertLess(html.index('data-dia="0"'), html.index('name="fecha_hora"'))
        self.assertLess(html.index('name="fecha_hora"'), html.index('data-dia="1"'))
        primera, segunda = guardada.actividades.all()
        self.assertRedirects(self.client.post(editar, {
            **self.datos,
            'actividades-INITIAL_FORMS': 2,
            'actividades-0-id': primera.pk,
            'actividades-1-id': segunda.pk,
        }), self.lista_url)
        guardada.refresh_from_db()
        segunda.refresh_from_db()
        self.assertEqual(guardada.dias_adicionales, dias)
        self.assertEqual(segunda.dia, 1)

    def test_solo_puede_gestionar_programaciones_de_su_grupo(self):
        self.client.post(self.nueva_url, self.datos)
        ajena = programacion.objects.get()
        ajena.grupo = self.otro_grupo
        ajena.save(update_fields=['grupo'])
        self.assertQuerySetEqual(self.client.get(self.lista_url).context['object_list'], [])
        url = reverse('planificacion:programacion_editar', args=[ajena.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, self.datos).status_code, 404)
        self.datos['grupo'] = self.otro_grupo.pk
        response = self.client.post(self.nueva_url, self.datos)
        self.assertIn('grupo', response.context['form'].errors)
        self.assertEqual(programacion.objects.count(), 1)

    def test_paginas_principales(self):
        self.assertRedirects(self.client.get(reverse('planificacion:planificacion')), self.lista_url)
        self.assertContains(self.client.get(reverse('grupo:grupo')), self.grupo.nombre)
        self.client.force_login(get_user_model().objects.create_user(username='sin-grupo'))
        self.assertContains(self.client.get(reverse('grupo:grupo')), 'sin-grupo')
        self.assertContains(self.client.get(reverse('usuario:perfil')), 'sin-grupo')
        self.assertEqual(self.client.get(self.nueva_url).status_code, 403)

    def test_listados_de_actividades_y_objetivos(self):
        primero = objetivo.objects.create(nombre='Convivencia 00')
        objetivo.objects.bulk_create([
            objetivo(nombre=f'Convivencia {numero:02}') for numero in range(1, 21)
        ])
        otra = objetivo.objects.create(nombre='Orientación')
        juego = actividad.objects.create(nombre='Juego', descripcion='Ruta en equipo')
        juego.objetivo.add(primero)

        actividades = self.client.get(reverse('planificacion:actividades'), {'q': 'equipo'})
        self.assertContains(actividades, 'gestion-tabla')
        self.assertContains(actividades, 'Convivencia 00')
        editar_actividad = reverse('planificacion:actividad_editar', args=[juego.pk])
        self.assertContains(actividades, editar_actividad)
        formulario_actividad = self.client.get(editar_actividad)
        self.assertContains(formulario_actividad, 'Datos de la actividad')
        self.assertContains(formulario_actividad, 'name="objetivo"')
        self.assertContains(formulario_actividad, 'Objetivos asociados')
        editar_objetivo = reverse('planificacion:objetivo_editar', args=[primero.pk])
        self.assertContains(self.client.get(editar_objetivo), 'Nombre del objetivo')

        lista = reverse('planificacion:objetivos')
        primera = self.client.get(lista, {'q': 'Convivencia'})
        self.assertContains(primera, 'Página 1 de 2')
        self.assertContains(primera, '?q=Convivencia&amp;page=2')
        self.assertNotContains(primera, reverse('planificacion:objetivo_editar', args=[otra.pk]))
        segunda = self.client.get(lista, {'q': 'Convivencia', 'page': 2})
        self.assertContains(segunda, 'Convivencia 20')
        self.assertNotContains(segunda, 'Convivencia 00')

    def test_borrado_exige_permiso_confirmacion_y_grupo(self):
        self.client.post(self.nueva_url, self.datos)
        actual = programacion.objects.get()
        actividad_ids = tuple(actual.actividades.values_list('pk', flat=True))
        borrar = reverse('planificacion:programacion_eliminar', args=[actual.pk])
        self.assertNotContains(self.client.get(self.lista_url), borrar)
        self.assertEqual(self.client.post(borrar).status_code, 403)

        perfil = self.usuario.perfil
        perfil.rol = RolCuenta.JEFE_GRUPO
        perfil.save(update_fields=['rol'])
        self.assertContains(self.client.get(self.lista_url), borrar)
        self.assertContains(self.client.get(borrar), 'todas sus actividades asociadas')
        self.assertTrue(programacion.objects.filter(pk=actual.pk).exists())
        self.assertEqual(self.client.delete(borrar).status_code, 405)

        actual.grupo = self.otro_grupo
        actual.save(update_fields=['grupo'])
        self.assertEqual(self.client.post(borrar).status_code, 404)
        actual.grupo = self.grupo
        actual.save(update_fields=['grupo'])
        self.assertRedirects(self.client.post(borrar), self.lista_url)
        self.assertFalse(programacion.objects.filter(pk=actual.pk).exists())
        self.assertFalse(actual.actividades.filter(pk__in=actividad_ids).exists())

    def test_alcance_de_programaciones_por_rol_grupo_y_rama(self):
        self.assertRedirects(self.client.post(self.nueva_url, self.datos), self.lista_url)
        propia = programacion.objects.get()
        otra_rama = rama.objects.create(nombre='Otra rama', color='#456789')
        mismos_datos = {'fecha_hora': propia.fecha_hora, 'lugar': 'Local', 'n_educandos': 8}
        de_otra_rama = programacion.objects.create(
            grupo=self.grupo, rama=otra_rama, **mismos_datos,
        )
        de_otro_grupo = programacion.objects.create(
            grupo=self.otro_grupo, rama=self.rama, **mismos_datos,
        )
        perfil = self.usuario.perfil
        for rol in RolCuenta:
            if rol == RolCuenta.ADMIN:
                continue
            with self.subTest(rol=rol):
                perfil.rol = rol
                perfil.save(update_fields=['rol'])
                esperadas = [propia]
                if rol in (RolCuenta.JEFE_GRUPO, RolCuenta.MESA_PEDAGOGICA):
                    esperadas.append(de_otra_rama)
                self.assertCountEqual(
                    self.client.get(self.lista_url).context['object_list'], esperadas,
                )

        perfil.rol = RolCuenta.COORDINADOR_RAMA
        perfil.save(update_fields=['rol'])
        editar = reverse('planificacion:programacion_editar', args=[de_otra_rama.pk])
        self.assertEqual(self.client.get(editar).status_code, 404)
        PermisosRol.objects.create(rol=perfil.rol, eliminar_programaciones=True)
        borrar = reverse('planificacion:programacion_eliminar', args=[de_otra_rama.pk])
        self.assertEqual(self.client.post(borrar).status_code, 404)
        alta = self.client.post(self.nueva_url, {**self.datos, 'rama': otra_rama.pk})
        self.assertIn('rama', alta.context['form'].errors)
        self.assertEqual(programacion.objects.count(), 3)

        admin = get_user_model().objects.create_superuser(username='admin-de-ambito')
        self.client.force_login(admin)
        self.assertCountEqual(
            self.client.get(self.lista_url).context['object_list'],
            [propia, de_otra_rama, de_otro_grupo],
        )
        jefe = reverse('usuario:roles_editar', args=[RolCuenta.JEFE_GRUPO])
        self.assertEqual(self.client.get(jefe).context['form'].fields['alcance_programaciones'].choices, [
            ('grupo', 'Ver grupo'), ('rama', 'Ver rama'),
        ])
        self.assertRedirects(self.client.post(jefe, {
            'ver_programaciones': 'on', 'alcance_programaciones': AlcanceProgramaciones.RAMA,
        }), jefe)
        perfil.rol = RolCuenta.JEFE_GRUPO
        perfil.save(update_fields=['rol'])
        self.client.force_login(self.usuario)
        self.assertCountEqual(self.client.get(self.lista_url).context['object_list'], [propia])

        self.client.force_login(admin)
        Perfil.objects.create(user=admin, rol=RolCuenta.ADMIN, grupo=self.grupo, rama=self.rama)
        configurar_admin = reverse('usuario:roles_editar', args=[RolCuenta.ADMIN])
        self.assertContains(self.client.get(configurar_admin), 'Ver todo')
        self.assertRedirects(self.client.post(configurar_admin, {
            'ver_programaciones': 'on', 'alcance_programaciones': AlcanceProgramaciones.GRUPO,
        }), configurar_admin)
        self.assertCountEqual(
            self.client.get(self.lista_url).context['object_list'],
            [propia, de_otra_rama],
        )
        admin_listado = self.client.get(reverse('admin:planificacion_programacion_changelist'))
        self.assertCountEqual(admin_listado.context['cl'].result_list, [propia, de_otra_rama])

    def test_admin_configura_permisos_y_se_aplican_al_rol(self):
        self.client.post(self.nueva_url, self.datos)
        actual = programacion.objects.get()
        roles = reverse('usuario:roles')
        configurar = reverse('usuario:roles_editar', args=[RolCuenta.RESPONSABLE])
        editar = reverse('planificacion:programacion_editar', args=[actual.pk])
        borrar = reverse('planificacion:programacion_eliminar', args=[actual.pk])
        self.assertNotContains(self.client.get(reverse('home')), roles)
        self.assertEqual(self.client.get(roles).status_code, 403)
        self.assertEqual(self.client.post(configurar, {'ver_programaciones': 'on'}).status_code, 403)

        admin = get_user_model().objects.create_superuser(username='admin-pruebas')
        self.client.force_login(admin)
        self.assertContains(self.client.get(reverse('home')), roles)
        self.assertContains(self.client.get(configurar), 'Eliminar programaciones')
        invalido = self.client.post(configurar, {
            'eliminar_programaciones': 'on', 'alcance_programaciones': AlcanceProgramaciones.RAMA,
        })
        self.assertContains(invalido, 'Activa este permiso')
        self.assertFalse(PermisosRol.objects.filter(rol=RolCuenta.RESPONSABLE).exists())
        alcance_invalido = self.client.post(configurar, {
            'ver_programaciones': 'on', 'alcance_programaciones': AlcanceProgramaciones.TODO,
        })
        self.assertIn('alcance_programaciones', alcance_invalido.context['form'].errors)
        self.assertRedirects(self.client.post(configurar, {
            'ver_programaciones': 'on', 'eliminar_programaciones': 'on',
            'alcance_programaciones': AlcanceProgramaciones.RAMA,
        }), configurar)

        self.client.force_login(self.usuario)
        listado = self.client.get(self.lista_url)
        self.assertNotContains(listado, editar)
        self.assertContains(listado, borrar)
        self.assertEqual(self.client.get(editar).status_code, 403)
        self.assertEqual(self.client.get(self.nueva_url).status_code, 403)
        self.assertEqual(self.client.get(reverse('planificacion:actividades')).status_code, 403)
        self.assertRedirects(self.client.post(borrar), self.lista_url)

