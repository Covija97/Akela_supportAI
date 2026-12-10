from io import BytesIO

from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.http import FileResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views import generic
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.duration import duration_string
from django.utils.text import slugify

from apps.grupo.models import color_hexadecimal
from apps.planificacion import models, forms
from apps.usuario.permisos import ambito_programaciones, puede_planificar
from config.listados import ListadoView

# Create your views here.
web_name = "Akela"

# Main view ------------------------------------------------------------
def planificacion(request):
    for recurso in ('programaciones', 'actividades', 'objetivos'):
        if puede_planificar(request, recurso):
            return redirect(f'planificacion:{recurso}')
    raise PermissionDenied


@require_GET
@never_cache
def buscar_actividades(request):
    if not puede_planificar(request, 'actividades'):
        raise PermissionDenied
    consulta = request.GET.get('q', '').strip()
    if not consulta:
        return JsonResponse({'actividades': [], 'siguiente': None})

    actividades = models.actividad.objects.filter(
        Q(nombre__icontains=consulta) | Q(descripcion__icontains=consulta),
    ).order_by('nombre', 'pk').values('id', 'nombre', 'descripcion', 'materiales', 'duracion')
    pagina = Paginator(actividades, 10).get_page(request.GET.get('page'))
    return JsonResponse({
        'actividades': [
            {**actividad, 'duracion': duration_string(actividad['duracion'])}
            for actividad in pagina
        ],
        'siguiente': pagina.next_page_number() if pagina.has_next() else None,
    })


class PermisoPlanificacionMixin:
    recurso = ''
    accion = 'ver'

    def dispatch(self, request, *args, **kwargs):
        if not puede_planificar(request, self.recurso, self.accion):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class ListadoPlanificacion(PermisoPlanificacionMixin, ListadoView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if not puede_planificar(self.request, self.recurso, 'crear'):
            context['url_create'] = ''
        if not puede_planificar(self.request, self.recurso, 'editar'):
            context['url_update'] = ''
        return context

# Programacion views ------------------------------------------------------------
class AmbitoProgramacionMixin:
    def get_queryset(self):
        queryset = super().get_queryset()
        ambito = ambito_programaciones(self.request)
        return queryset.filter(**ambito) if ambito is not None else queryset.none()


class programaciones(AmbitoProgramacionMixin, ListadoPlanificacion):
    recurso = 'programaciones'
    queryset = models.programacion.objects.select_related('grupo', 'rama').order_by('-fecha_hora', '-pk')
    campos_busqueda = ('grupo__nombre', 'rama__nombre', 'lugar')
    template_name = 'planif_list.html'
    titulo = 'Programaciones'
    url_create = 'planificacion:programacion_nueva'
    texto_crear = 'Nueva programación'
    texto_busqueda = 'Buscar por grupo, rama o lugar'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['url_detail'] = 'planificacion:programacion_detalle'
        context['texto_detalle'] = 'Ver programación'
        if ambito_programaciones(self.request) is None:
            context['url_create'] = ''
        if puede_planificar(self.request, self.recurso, 'eliminar'):
            context['url_delete'] = 'planificacion:programacion_eliminar'
        return context

class ProgramacionDetalle(AmbitoProgramacionMixin, PermisoPlanificacionMixin, generic.DetailView):
    recurso = 'programaciones'
    queryset = models.programacion.objects.select_related('grupo', 'rama')
    template_name = 'programacion_detalle.html'
    incluye_comentarios = True

    def get(self, request, *args, **kwargs):
        if 'actividad_pk' not in kwargs:
            return super().get(request, *args, **kwargs)
        self.object = self.get_object()
        actividad = self.get_actividad(kwargs['actividad_pk'])
        return self.render_panel(actividad, self.get_form_comentario(actividad))

    def get_form_comentario(self, actividad):
        if puede_planificar(self.request, self.recurso, 'comentar'):
            return forms.ComentarioActividadForm(auto_id=f'comentario-{actividad.pk}-%s')
        return None

    def get_actividades(self):
        actividades = self.object.actividades.all()
        if not self.incluye_comentarios:
            return actividades
        pendientes = models.ComentarioActividad.objects.filter(corregido_en__isnull=True).select_related('autor')
        return actividades.prefetch_related(Prefetch(
            'comentarios', queryset=pendientes, to_attr='comentarios_pendientes',
        ))

    def get_actividad(self, pk):
        return get_object_or_404(self.get_actividades(), pk=pk)

    def render_panel(self, actividad, form, *, aviso='', status=200):
        return render(
            self.request, 'programacion_comentarios.html',
            {
                'ficha': {'actividad': actividad, 'form': form},
                'panel_comentarios': True,
                'aviso_comentarios': aviso,
                'puede_resolver_comentarios': puede_planificar(self.request, self.recurso, 'comentar'),
            },
            status=status,
        )

    def get_context_data(self, actividad_comentada=None, form_comentario=None, **kwargs):
        context = super().get_context_data(**kwargs)
        puede_comentar = self.incluye_comentarios and puede_planificar(self.request, self.recurso, 'comentar')
        inicio = timezone.template_localtime(self.object.fecha_hora).replace(tzinfo=None)
        otros_inicios = [parse_datetime(dia) for dia in self.object.dias_adicionales]
        dias = {
            indice: {'numero': indice + 1, 'inicio': fecha, 'hora': fecha, 'fichas': []}
            for indice, fecha in enumerate([inicio, *otros_inicios])
        }
        for actividad in self.get_actividades():
            form = None
            if puede_comentar:
                form = form_comentario if actividad.pk == actividad_comentada else forms.ComentarioActividadForm(
                    auto_id=f'comentario-{actividad.pk}-%s',
                )
            dia = dias.setdefault(actividad.dia, {
                'numero': actividad.dia + 1, 'inicio': None, 'hora': None, 'fichas': [],
            })
            hora = dia['hora']
            dia['fichas'].append({
                'actividad': actividad, 'form': form, 'hora': hora,
                'otro_dia': hora and hora.date() != dia['inicio'].date(),
                'duracion': duration_string(actividad.duracion),
            })
            if hora is not None:
                dia['hora'] += actividad.duracion
        puede_editar = puede_planificar(self.request, self.recurso, 'editar')
        color_rama = self.object.rama.color
        context.update(
            page_name='Programación',
            dias_programacion=dias.values(),
            tiene_actividades=any(dia['fichas'] for dia in dias.values()),
            primera_fecha=inicio,
            ultima_fecha=next((fecha for fecha in reversed(otros_inicios) if fecha), inicio),
            color_documento=color_rama if color_hexadecimal.regex.fullmatch(color_rama) else None,
            puede_editar=puede_editar,
            puede_resolver_comentarios=puede_comentar,
        )
        return context

    def post(self, request, *args, **kwargs):
        if 'comentario_pk' in kwargs:
            return self.resolver_comentario(kwargs['actividad_pk'], kwargs['comentario_pk'])
        if not puede_planificar(request, self.recurso, 'comentar'):
            raise PermissionDenied
        self.object = self.get_object()
        actividad = self.get_actividad(kwargs['actividad_pk'])
        en_panel = request.GET.get('panel') == '1'
        form = forms.ComentarioActividadForm(request.POST, auto_id=f'comentario-{actividad.pk}-%s')
        if not form.is_valid():
            if en_panel:
                return self.render_panel(actividad, form, status=422)
            return self.render_to_response(self.get_context_data(
                actividad_comentada=actividad.pk, form_comentario=form,
            ))
        comentario = form.save(commit=False)
        comentario.actividad = actividad
        comentario.autor = request.user
        comentario.save()
        return self.responder_comentario(actividad, 'Comentario publicado.')

    def resolver_comentario(self, actividad_pk, comentario_pk):
        if not puede_planificar(self.request, self.recurso, 'comentar'):
            raise PermissionDenied
        self.object = self.get_object()
        actividad = self.get_actividad(actividad_pk)
        comentario = get_object_or_404(actividad.comentarios, pk=comentario_pk)
        actividad.comentarios.filter(pk=comentario.pk, corregido_en__isnull=True).update(
            corregido_en=timezone.now(),
        )
        return self.responder_comentario(actividad, 'Comentario marcado como corregido.')

    def responder_comentario(self, actividad, aviso):
        if self.request.GET.get('panel') == '1':
            actividad = self.get_actividad(actividad.pk)
            return self.render_panel(actividad, self.get_form_comentario(actividad), aviso=aviso)
        messages.success(self.request, aviso)
        detalle = reverse('planificacion:programacion_detalle', args=[self.object.pk])
        return redirect(f'{detalle}#actividad-{actividad.pk}')


class ProgramacionPDF(ProgramacionDetalle):
    incluye_comentarios = False
    http_method_names = ['get', 'head']
    descargar = True

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()
        from .pdf import generar_programacion_pdf

        contexto = self.get_context_data()
        grupo = self.object.grupo
        encabezado = grupo.encabezado
        pdf = generar_programacion_pdf(
            self.object, contexto['dias_programacion'], contexto['primera_fecha'],
            contexto['ultima_fecha'], contexto['color_documento'],
            encabezado.logos.all() if encabezado else (),
        )
        nombre_grupo = slugify(grupo.nombre) or 'grupo-scout'
        fecha = contexto['primera_fecha'].date().isoformat()
        respuesta = FileResponse(
            BytesIO(pdf), as_attachment=self.descargar, filename=f'programacion-{nombre_grupo}-{fecha}.pdf',
            content_type='application/pdf',
        )
        respuesta['Cache-Control'] = 'private, no-store'
        return respuesta


class ProgramacionFormMixin(AmbitoProgramacionMixin, PermisoPlanificacionMixin):
    recurso = 'programaciones'
    model = models.programacion
    form_class = forms.ProgramacionDocumentoForm
    template_name = 'programacion_documento.html'
    success_url = reverse_lazy('planificacion:programaciones')

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        ambito = ambito_programaciones(self.request)
        if ambito is None:
            raise PermissionDenied
        for campo, pk in ambito.items():
            seleccion = form.fields[campo]
            seleccion.queryset = seleccion.queryset.filter(pk=pk)
            form.initial.setdefault(campo, pk)
        return form

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        data = self.request.POST if self.request.method == 'POST' else None
        context['web_name'] = web_name
        context['page_name'] = self.page_name
        dias = context['form'].dias_para_mostrar()
        formset = forms.actividadDocumentoFormSet(
            data,
            instance=self.object,
            total_dias=1 + len(dias),
            form_kwargs={
                'responsables': context['form'].responsables_para_mostrar(),
                'responsables_anteriores': self.object.responsables_asistentes if self.object else (),
            },
        )
        horarios = [
            {'indice': indice, 'numero': indice + 1, 'inicio': inicio, 'actividades': []}
            for indice, inicio in enumerate(['', *dias])
        ]
        horarios_por_indice = {str(dia['indice']): dia for dia in horarios}
        pendientes_por_actividad = {}
        if self.object and self.object.pk:
            pendientes = models.ComentarioActividad.objects.filter(
                actividad__programacion=self.object, corregido_en__isnull=True,
            ).values('actividad_id').annotate(total=Count('pk')).order_by()
            pendientes_por_actividad = {fila['actividad_id']: fila['total'] for fila in pendientes}
        for actividad in formset.forms:
            dia = actividad['dia'].value()
            indice = dia if dia not in (None, '') else actividad.instance.dia
            horarios_por_indice.get(str(indice), horarios[0])['actividades'].append(actividad)
            actividad.comentarios_pendientes = pendientes_por_actividad.get(actividad.instance.pk, 0)
        context['dias_documento'] = horarios
        context['formset'] = formset
        context['catalogo_disponible'] = puede_planificar(self.request, 'actividades')
        return context

    def form_valid(self, form):
        context = self.get_context_data(form=form)
        formset = context['formset']
        if not formset.is_valid():
            return self.render_to_response(context)
        with transaction.atomic():
            self.object = form.save()
            formset.instance = self.object
            formset.save()
        return HttpResponseRedirect(self.get_success_url())


class programacion_nueva(ProgramacionFormMixin, generic.CreateView):
    accion = 'crear'
    page_name = 'Nueva programación'


class programacion_editar(ProgramacionFormMixin, generic.UpdateView):
    accion = 'editar'
    page_name = 'Editar programación'


class programacion_eliminar(
    AmbitoProgramacionMixin, PermisoPlanificacionMixin, SuccessMessageMixin, generic.DeleteView
):
    recurso = 'programaciones'
    accion = 'eliminar'
    model = models.programacion
    template_name = 'programacion_eliminar.html'
    extra_context = {'page_name': 'Eliminar programación'}
    success_url = reverse_lazy('planificacion:programaciones')
    success_message = 'Programación eliminada.'
    http_method_names = ['get', 'post', 'head', 'options']


class actividades(ListadoPlanificacion):
    recurso = 'actividades'
    queryset = models.actividad.objects.prefetch_related('objetivo').order_by('nombre', 'pk')
    campos_busqueda = ('nombre', 'descripcion')
    template_name = 'actividades_lista.html'
    titulo = 'Actividades'
    url_update = 'planificacion:actividad_editar'
    url_create = 'planificacion:actividad_nueva'
    texto_crear = 'Nueva actividad'
    texto_busqueda = 'Buscar por nombre o descripción'

class FormularioCatalogoMixin(PermisoPlanificacionMixin):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_name'] = self.page_name
        context['subtitulo'] = self.object.nombre if self.object else ''
        context['texto_guardar'] = 'Guardar cambios' if self.object else self.texto_crear
        return context


class FormularioActividadMixin(FormularioCatalogoMixin):
    recurso = 'actividades'
    model = models.actividad
    template_name = 'actividad_formulario.html'
    success_url = reverse_lazy('planificacion:actividades')
    form_class = forms.ActividadCatalogoForm
    texto_crear = 'Crear actividad'


class actividad_nueva(FormularioActividadMixin, generic.CreateView):
    accion = 'crear'
    page_name = 'Nueva actividad'


class actividad_editar(FormularioActividadMixin, generic.UpdateView):
    accion = 'editar'
    page_name = 'Editar actividad'

# Programacion views ------------------------------------------------------------
class objetivos(ListadoPlanificacion):
    recurso = 'objetivos'
    queryset = models.objetivo.objects.order_by('nombre', 'pk')
    template_name = 'objetivos_lista.html'
    titulo = 'Objetivos'
    url_update = 'planificacion:objetivo_editar'
    url_create = 'planificacion:objetivo_nuevo'
    texto_crear = 'Nuevo objetivo'

class FormularioObjetivoMixin(FormularioCatalogoMixin):
    recurso = 'objetivos'
    model = models.objetivo
    template_name = 'planif_create.html'
    success_url = reverse_lazy('planificacion:objetivos')
    form_class = forms.ObjetivoCatalogoForm
    texto_crear = 'Crear objetivo'


class objetivo_nuevo(FormularioObjetivoMixin, generic.CreateView):
    accion = 'crear'
    page_name = 'Nuevo objetivo'


class objetivo_editar(FormularioObjetivoMixin, generic.UpdateView):
    accion = 'editar'
    page_name = 'Editar objetivo'
