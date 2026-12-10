from .models import AlcanceProgramaciones, PermisosRol, RolCuenta


def permisos_del_rol(request):
    if not hasattr(request, '_permisos_del_rol'):
        usuario = request.user
        if not usuario.is_authenticated:
            return None
        if usuario.is_superuser:
            rol = RolCuenta.ADMIN
        else:
            perfil = getattr(usuario, 'perfil', None)
            rol = perfil.rol if perfil and perfil.rol != RolCuenta.ADMIN else RolCuenta.RESPONSABLE
        request._permisos_del_rol = PermisosRol.para_rol(rol)
    return request._permisos_del_rol


def puede_planificar(request, recurso, accion='ver'):
    permisos = permisos_del_rol(request)
    if not permisos or not getattr(permisos, f'ver_{recurso}'):
        return False
    return getattr(permisos, f'{accion}_{recurso}')


def ambito_programaciones(request):
    permisos = permisos_del_rol(request)
    if permisos is None:
        return None
    alcance = permisos.alcance_efectivo
    if alcance == AlcanceProgramaciones.TODO:
        return {}

    perfil = getattr(request.user, 'perfil', None)
    if not perfil or perfil.grupo_id is None:
        return None

    ambito = {'grupo': perfil.grupo_id}
    if alcance == AlcanceProgramaciones.RAMA:
        if perfil.rama_id is None:
            return None
        ambito['rama'] = perfil.rama_id
    return ambito
