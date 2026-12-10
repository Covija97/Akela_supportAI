from django.contrib import messages
from django.contrib.auth.mixins import UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from config.listados import ListadoView

from .forms import EncabezadoForm, GrupoForm, LogosEncabezadoFormSet
from .models import Encabezado, LogoEncabezado
from .models import grupo as Grupo

web_name = "Akela"
# Create your views here.
def grupo(request):
    perfil = getattr(request.user, 'perfil', None)
    grupo_scout = perfil.grupo if perfil else None
    context = {
        "web_name": web_name,
        "page_name": f"Grupo Scout {grupo_scout.nombre}" if grupo_scout else "Grupo Scout",
        "perfil": perfil,
        "grupo": grupo_scout,
    }
    return render(request, "grupo.html", context)


class GruposView(UserPassesTestMixin, ListadoView):
    queryset = Grupo.objects.order_by('nombre', 'pk')
    template_name = 'grupos_lista.html'
    titulo = 'Grupos'
    url_create = 'grupo:grupo_nuevo'
    url_update = 'grupo:grupo_editar'
    texto_crear = 'Nuevo grupo'

    def test_func(self):
        return self.request.user.is_superuser


class EncabezadosView(UserPassesTestMixin, ListadoView):
    queryset = Encabezado.objects.order_by('nombre', 'pk')
    template_name = 'encabezados_lista.html'
    titulo = 'Encabezados'
    url_create = 'grupo:encabezado_nuevo'
    url_update = 'grupo:encabezado_editar'
    texto_crear = 'Nuevo encabezado'
    texto_busqueda = 'Buscar por nombre'

    def test_func(self):
        return self.request.user.is_superuser


@require_http_methods(['GET', 'POST'])
def encabezado_formulario(request, pk=None):
    if not request.user.is_superuser:
        raise PermissionDenied
    encabezado = get_object_or_404(Encabezado, pk=pk) if pk is not None else Encabezado()
    datos = request.POST if request.method == 'POST' else None
    form = EncabezadoForm(datos, instance=encabezado)
    archivos = request.FILES if datos is not None else None
    logos = LogosEncabezadoFormSet(datos, archivos, instance=encabezado)
    if request.method == 'POST' and form.is_valid() and logos.is_valid():
        with transaction.atomic():
            encabezado = form.save()
            logos.save(commit=False)
            for logo in logos.deleted_objects:
                logo.delete()
            for orden, formulario in enumerate(logos.ordered_forms, start=1):
                logo = formulario.instance
                anterior = formulario.initial.get('imagen')
                logo.encabezado = encabezado
                logo.orden = orden
                logo.save()
                if anterior and anterior.name != logo.imagen.name:
                    transaction.on_commit(lambda archivo=anterior: archivo.storage.delete(archivo.name), robust=True)
        messages.success(request, 'Encabezado guardado.')
        return redirect('grupo:encabezados')
    return render(request, 'encabezado_formulario.html', {
        'page_name': 'Editar encabezado' if pk is not None else 'Nuevo encabezado',
        'form': form,
        'logos': logos,
    })


@require_safe
def encabezado_logo(request, pk):
    logo = get_object_or_404(LogoEncabezado, pk=pk)
    try:
        return FileResponse(logo.imagen.open('rb'))
    except FileNotFoundError as exc:
        raise Http404 from exc


@require_http_methods(['GET', 'POST'])
def grupo_formulario(request, pk=None):
    if not request.user.is_superuser:
        raise PermissionDenied

    actual = get_object_or_404(Grupo, pk=pk) if pk is not None else None
    nombre = actual.nombre if actual else ''
    perfil = getattr(request.user, 'perfil', None)
    es_grupo_propio = actual and perfil and perfil.grupo_id == actual.pk
    volver = 'grupo:grupo' if es_grupo_propio else 'grupo:grupos'
    if request.method == 'POST':
        form = GrupoForm(request.POST, request.FILES, instance=actual)
        if form.is_valid():
            form.save()
            if actual is None:
                messages.success(request, 'Grupo creado.')
            return redirect(volver)
    else:
        form = GrupoForm(instance=actual)

    return render(request, 'grupo_formulario.html', {
        'web_name': web_name,
        'page_name': 'Editar grupo' if actual else 'Nuevo grupo',
        'subtitulo': nombre,
        'form': form,
        'volver': volver,
        'texto_guardar': 'Guardar cambios' if actual else 'Crear grupo',
    })
