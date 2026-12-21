from django.urls import reverse

from apps.usuario.permisos import permisos_del_rol


def navegacion(request):
    if not request.user.is_authenticated:
        return {}

    permisos = permisos_del_rol(request)
    administrador = request.user.is_superuser
    secciones = (
        ('planificacion', 'Planificación', (
            ('Programaciones', 'planificacion:programaciones', 'planificacion:programacion', permisos.ver_programaciones),
            ('Calendario', 'planificacion:calendario', None, permisos.ver_programaciones),
            ('Actividades', 'planificacion:actividades', 'planificacion:actividad', permisos.ver_actividades),
            ('Objetivos', 'planificacion:objetivos', 'planificacion:objetivo', permisos.ver_objetivos),
        )),
        ('campamentos', 'Campamentos y salidas', (
            ('Lugares de campamento', 'campamentos:lugares', 'campamentos:lugar', True),
            ('Rutas', 'campamentos:rutas', 'campamentos:ruta', True),
        )),
        ('grupos', 'Grupos', (
            ('Mi grupo', 'grupo:grupo', None, True),
        )),
        ('administracion', 'Administración', (
            ('Gestionar grupos', 'grupo:grupos', 'grupo:grupo_', administrador),
            ('Encabezados PDF', 'grupo:encabezados', 'grupo:encabezado', administrador),
            ('Diseño PDF', 'planificacion:diseno_pdf', None, administrador),
            ('Usuarios', 'usuario:usuarios', 'usuario:usuario', administrador),
            ('Roles y permisos', 'usuario:roles', 'usuario:roles', administrador),
        )),
    )
    actual = request.resolver_match.view_name if request.resolver_match else ''
    grupos = []
    for codigo, titulo, destinos in secciones:
        enlaces = [
            {
                'titulo': nombre,
                'url': reverse(destino),
                'actual': actual == destino,
                'activo': actual == destino or bool(prefijo and actual.startswith(prefijo)),
            }
            for nombre, destino, prefijo, visible in destinos if visible
        ]
        if enlaces:
            grupos.append({
                'codigo': codigo, 'titulo': titulo, 'enlaces': enlaces,
                'activo': any(enlace['activo'] for enlace in enlaces),
            })
    return {'secciones_navegacion': grupos, 'vista_actual': actual}
