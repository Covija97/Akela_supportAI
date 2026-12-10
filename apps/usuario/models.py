from django.db import models
from django.conf import settings

from apps.grupo.models import grupo, rama

class RolCuenta(models.TextChoices):
    ADMIN = 'admin', 'Admin'
    RESPONSABLE = 'responsable', 'Responsable'
    COORDINADOR_RAMA = 'coordinador_rama', 'Coordinador de rama'
    JEFE_GRUPO = 'jefe_grupo', 'Jefe de grupo'
    MESA_PEDAGOGICA = 'mesa_pedagogica', 'Mesa pedagógica'


class AlcanceProgramaciones(models.TextChoices):
    TODO = 'todo', 'Ver todo'
    GRUPO = 'grupo', 'Ver grupo'
    RAMA = 'rama', 'Ver rama'


class PermisosRol(models.Model):
    rol = models.CharField(max_length=20, choices=RolCuenta.choices, primary_key=True)
    ver_programaciones = models.BooleanField('Ver programaciones', default=True)
    alcance_programaciones = models.CharField(
        'Alcance de las programaciones', max_length=5,
        choices=AlcanceProgramaciones.choices, blank=True, default='',
    )
    crear_programaciones = models.BooleanField('Crear programaciones', default=True)
    editar_programaciones = models.BooleanField('Editar programaciones', default=True)
    comentar_programaciones = models.BooleanField('Comentar actividades de programaciones', default=False)
    eliminar_programaciones = models.BooleanField('Eliminar programaciones', default=False)
    ver_actividades = models.BooleanField('Ver actividades', default=True)
    crear_actividades = models.BooleanField('Crear actividades', default=True)
    editar_actividades = models.BooleanField('Editar actividades', default=True)
    ver_objetivos = models.BooleanField('Ver objetivos', default=True)
    crear_objetivos = models.BooleanField('Crear objetivos', default=True)
    editar_objetivos = models.BooleanField('Editar objetivos', default=True)
    crear_rutas = models.BooleanField('Crear rutas', default=False)
    eliminar_rutas = models.BooleanField('Eliminar rutas', default=False)
    eliminar_lugares_campamento = models.BooleanField('Eliminar lugares de campamento', default=False)

    @classmethod
    def para_rol(cls, rol):
        return cls.objects.filter(rol=rol).first() or cls(
            rol=rol,
            eliminar_programaciones=rol in (RolCuenta.ADMIN, RolCuenta.JEFE_GRUPO),
            comentar_programaciones=rol == RolCuenta.ADMIN,
            crear_rutas=rol == RolCuenta.ADMIN,
            eliminar_rutas=rol == RolCuenta.ADMIN,
            eliminar_lugares_campamento=rol == RolCuenta.ADMIN,
        )

    @property
    def alcances_disponibles(self):
        if self.rol == RolCuenta.ADMIN:
            return (AlcanceProgramaciones.TODO, AlcanceProgramaciones.GRUPO, AlcanceProgramaciones.RAMA)
        if self.rol in (RolCuenta.JEFE_GRUPO, RolCuenta.MESA_PEDAGOGICA):
            return (AlcanceProgramaciones.GRUPO, AlcanceProgramaciones.RAMA)
        return (AlcanceProgramaciones.RAMA,)

    @property
    def alcance_efectivo(self):
        if self.alcance_programaciones in self.alcances_disponibles:
            return self.alcance_programaciones
        return self.alcances_disponibles[0]

    @property
    def ver_planificacion(self):
        return self.ver_programaciones or self.ver_actividades or self.ver_objetivos


class Perfil(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='perfil'
    )
    reg_date = models.DateTimeField(auto_now_add=True)
    rol = models.CharField(max_length=20, choices=RolCuenta.choices, default=RolCuenta.RESPONSABLE)
    grupo = models.ForeignKey(grupo, on_delete=models.PROTECT, blank=True, null=True)
    rama = models.ForeignKey(rama, on_delete=models.PROTECT, blank=True, null=True)

    def __str__(self):
        return self.user.get_full_name() or self.user.username
