from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from apps.usuario.permisos import permisos_del_rol

from .forms import FotoCampamentoForm, LugarCampamentoForm, RutaForm
from .models import FotoCampamento, LugarCampamento, Ruta
from .proximidad import RADIO_RUTAS_CERCANAS_KM, rutas_cercanas


@require_safe
def rutas(request):
    registros = list(Ruta.objects.order_by('nombre', 'pk'))
    return render(request, 'campamentos/rutas.html', {
        'page_name': 'Rutas',
        'rutas': registros,
        'permisos_rutas': permisos_del_rol(request),
        'trazados': [{'id': ruta.pk, 'puntos': ruta.puntos} for ruta in registros],
    })


@require_safe
def ruta_detalle(request, pk):
    ruta = get_object_or_404(Ruta, pk=pk)
    return render(request, 'campamentos/ruta_detalle.html', {
        'page_name': ruta.nombre,
        'ruta_individual': ruta,
        'rutas': [ruta],
        'permisos_rutas': permisos_del_rol(request),
        'trazados': [{'id': ruta.pk, 'puntos': ruta.puntos}],
    })


@require_http_methods(['GET', 'POST'])
def ruta_formulario(request, pk=None):
    permisos = permisos_del_rol(request)
    autorizado = permisos and permisos.crear_rutas if pk is None else request.user.is_superuser
    if not autorizado:
        raise PermissionDenied
    ruta = get_object_or_404(Ruta, pk=pk) if pk is not None else None
    datos = request.POST if request.method == 'POST' else None
    form = RutaForm(datos, instance=ruta)
    if datos is not None and form.is_valid():
        guardada = form.save()
        messages.success(request, 'Ruta guardada.')
        if ruta is not None:
            return redirect('campamentos:ruta_detalle', pk=guardada.pk)
        return redirect(f'{reverse("campamentos:rutas")}#ruta-{guardada.pk}')
    return render(request, 'campamentos/ruta_formulario.html', {
        'page_name': 'Editar ruta' if ruta else 'Nueva ruta',
        'form': form,
        'url_cancelar': reverse('campamentos:ruta_detalle', args=[ruta.pk]) if ruta else reverse('campamentos:rutas'),
    })


@require_POST
def ruta_eliminar(request, pk):
    permisos = permisos_del_rol(request)
    if not permisos or not permisos.eliminar_rutas:
        raise PermissionDenied
    ruta = get_object_or_404(Ruta, pk=pk)
    ruta.delete()
    messages.success(request, 'Ruta eliminada.')
    return redirect('campamentos:rutas')


@require_safe
def lugares(request):
    lugares = list(LugarCampamento.objects.order_by('nombre', 'pk'))
    return render(request, 'campamentos/lugares.html', {
        'page_name': 'Lugares de campamento',
        'lugares': lugares,
        'puntos': _puntos_lugares(lugares),
    })


def _puntos_lugares(lugares):
    return [
        {'id': lugar.pk, 'latitud': float(lugar.latitud), 'longitud': float(lugar.longitud)}
        for lugar in lugares
    ]


@require_http_methods(['GET', 'POST'])
def lugar_detalle(request, pk):
    if request.method == 'POST' and not request.user.is_superuser:
        raise PermissionDenied
    lugar = get_object_or_404(LugarCampamento, pk=pk)
    form = None
    if request.user.is_superuser:
        form = FotoCampamentoForm(request.POST, request.FILES) if request.method == 'POST' else FotoCampamentoForm()
        if form.is_bound and form.is_valid():
            foto = form.save(commit=False)
            foto.lugar = lugar
            foto.save()
            messages.success(request, 'Foto añadida.')
            return redirect(f'{reverse("campamentos:lugar_detalle", args=[pk])}#fotos')
    rutas_disponibles = Ruta.objects.only('nombre', 'puntos').order_by('nombre', 'pk')
    permisos = permisos_del_rol(request)
    return render(request, 'campamentos/lugar_detalle.html', {
        'page_name': lugar.nombre,
        'lugar_individual': lugar,
        'lugares': [lugar],
        'puntos': _puntos_lugares([lugar]),
        'fotos': lugar.fotos.order_by('-pk'),
        'form_foto': form,
        'puede_eliminar_lugar': permisos and permisos.eliminar_lugares_campamento,
        'rutas_cercanas': rutas_cercanas(float(lugar.latitud), float(lugar.longitud), rutas_disponibles),
        'radio_rutas_cercanas': RADIO_RUTAS_CERCANAS_KM,
    })


@require_POST
def lugar_eliminar(request, pk):
    permisos = permisos_del_rol(request)
    if not permisos or not permisos.eliminar_lugares_campamento:
        raise PermissionDenied
    lugar = get_object_or_404(LugarCampamento, pk=pk)
    lugar.delete()
    messages.success(request, 'Lugar de campamento eliminado.')
    return redirect('campamentos:lugares')


@require_safe
def lugar_foto(request, pk, foto_pk):
    foto = get_object_or_404(FotoCampamento, pk=foto_pk, lugar_id=pk)
    try:
        return FileResponse(foto.imagen.open('rb'))
    except FileNotFoundError as exc:
        raise Http404 from exc


@require_http_methods(['GET', 'POST'])
def lugar_formulario(request, pk=None):
    if not request.user.is_superuser:
        raise PermissionDenied

    lugar = get_object_or_404(LugarCampamento, pk=pk) if pk is not None else None
    nombre = lugar.nombre if lugar else ''
    datos = request.POST if request.method == 'POST' else None
    form = LugarCampamentoForm(datos, instance=lugar)
    if datos is not None and form.is_valid():
        guardado = form.save()
        messages.success(request, 'Lugar actualizado.' if lugar else 'Lugar añadido al mapa.')
        return redirect(f'{reverse("campamentos:lugares")}#lugar-{guardado.pk}')

    return render(request, 'campamentos/lugar_formulario.html', {
        'page_name': 'Editar lugar' if lugar else 'Añadir lugar de campamento',
        'subtitulo': nombre,
        'form': form,
    })
