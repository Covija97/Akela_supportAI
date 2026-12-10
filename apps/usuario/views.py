from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import SetPasswordForm
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, render, redirect
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_http_methods

from config.listados import ListadoView

from .forms import EditarUsuarioForm, NuevoUsuarioForm, PermisosRolForm
from .models import PermisosRol, RolCuenta


def es_administrador(user):
    if not user.is_superuser:
        raise PermissionDenied
    return True


administrador_requerido = user_passes_test(es_administrador)

@login_required
def perfil(request):
    perfil = getattr(request.user, 'perfil', None)

    return render(request, 'perfil.html', {
        'user': request.user,
        'perfil': perfil,
        'page_name': 'Mi perfil',
    })


@login_required
@administrador_requerido
def perfil_editar(request):

    user = request.user

    if request.method == 'POST':

        user.first_name = request.POST.get('first_name', '').strip()
        user.last_name = request.POST.get('last_name', '').strip()
        user.email = request.POST.get('email', '').strip()

        user.save(update_fields=['first_name', 'last_name', 'email'])

        return redirect('usuario:perfil')
    context = {
        'user': user,
        'page_name': 'Editar perfil',
    }
    return render(request, 'perfil_editar.html', context)


@method_decorator(administrador_requerido, name='dispatch')
class UsuariosView(ListadoView):
    queryset = get_user_model().objects.select_related('perfil__grupo').order_by('username')
    campos_busqueda = ('username', 'first_name', 'last_name', 'email', 'perfil__grupo__nombre')
    template_name = 'usuarios/lista.html'
    titulo = 'Usuarios'
    url_create = 'usuario:usuario_nuevo'
    url_update = 'usuario:usuario_editar'
    texto_crear = 'Nuevo usuario'
    texto_busqueda = 'Buscar por nombre, correo o grupo'


@administrador_requerido
@require_http_methods(['GET', 'POST'])
def roles(request, rol=RolCuenta.ADMIN):
    try:
        rol = RolCuenta(rol)
    except ValueError as exc:
        raise Http404 from exc

    permisos = PermisosRol.para_rol(rol)
    datos = request.POST if request.method == 'POST' else None
    form = PermisosRolForm(datos, instance=permisos)
    if datos is not None and form.is_valid():
        PermisosRol.objects.update_or_create(rol=rol, defaults=form.cleaned_data)
        messages.success(request, f'Permisos de {rol.label} actualizados.')
        return redirect('usuario:roles_editar', rol=rol)

    return render(request, 'usuarios/roles.html', {
        'page_name': 'Roles',
        'roles': RolCuenta.choices,
        'rol_actual': rol,
        'form': form,
    })


@administrador_requerido
@require_http_methods(['GET', 'POST'])
def usuario_editar(request, pk=None):
    cuenta = get_object_or_404(get_user_model(), pk=pk) if pk is not None else None
    datos = request.POST if request.method == 'POST' else None
    if cuenta is None:
        form = NuevoUsuarioForm(datos)
    else:
        form = EditarUsuarioForm(datos, instance=cuenta)
        if cuenta == request.user:
            form.fields['rol'].disabled = True
            form.fields['is_active'].disabled = True
    if datos is not None and form.is_valid():
        with transaction.atomic():
            form.save()
            form.guardar_perfil()
        messages.success(request, 'Usuario actualizado.' if cuenta else 'Usuario creado.')
        return redirect('usuario:usuarios')
    return render(request, 'usuarios/formulario.html', {
        'cuenta': cuenta,
        'titulo': 'Editar usuario' if cuenta else 'Nuevo usuario',
        'form': form,
        'gestion_cuenta': True,
    })


@administrador_requerido
@require_http_methods(['GET', 'POST'])
def usuario_clave(request, pk):
    cuenta = get_object_or_404(get_user_model(), pk=pk)
    form = SetPasswordForm(cuenta, request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        if cuenta == request.user:
            update_session_auth_hash(request, cuenta)
        messages.success(request, 'Contraseña actualizada.')
        return redirect('usuario:usuario_editar', pk=pk)
    return render(request, 'usuarios/formulario.html', {
        'cuenta': cuenta,
        'titulo': 'Cambiar contraseña',
        'form': form,
    })


@administrador_requerido
@require_http_methods(['GET', 'POST'])
def usuario_eliminar(request, pk):
    cuenta = get_object_or_404(get_user_model(), pk=pk)
    if cuenta == request.user:
        raise PermissionDenied
    if request.method == 'POST':
        cuenta.delete()
        messages.success(request, 'Usuario eliminado.')
        return redirect('usuario:usuarios')
    return render(request, 'usuarios/eliminar.html', {'cuenta': cuenta})
