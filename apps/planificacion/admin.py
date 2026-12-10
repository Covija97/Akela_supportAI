from django.contrib import admin
from apps.planificacion import models
from apps.usuario.permisos import ambito_programaciones, puede_planificar


class PlanificacionAdmin(admin.ModelAdmin):
    recurso = ''

    def tiene_permiso(self, request, accion='ver'):
        return request.user.is_superuser and puede_planificar(request, self.recurso, accion)

    def has_module_permission(self, request):
        return self.tiene_permiso(request)

    def has_view_permission(self, request, obj=None):
        return self.tiene_permiso(request)

    def has_add_permission(self, request):
        return self.tiene_permiso(request, 'crear')

    def has_change_permission(self, request, obj=None):
        return self.tiene_permiso(request, 'editar')

    def has_delete_permission(self, request, obj=None):
        return self.tiene_permiso(request, 'editar')

# Register your models here.
@admin.register(models.objetivo)
class objetivoAdmin(PlanificacionAdmin):
    recurso = 'objetivos'

@admin.register(models.actividad)
class actividadAdmin(PlanificacionAdmin):
    recurso = 'actividades'

@admin.register(models.programacion)
class programacionAdmin(PlanificacionAdmin):
    recurso = 'programaciones'

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        ambito = ambito_programaciones(request)
        return queryset.filter(**ambito) if ambito is not None else queryset.none()

    def has_add_permission(self, request):
        return super().has_add_permission(request) and ambito_programaciones(request) is not None

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        ambito = ambito_programaciones(request)
        if ambito and db_field.name in ambito:
            modelo = db_field.remote_field.model
            kwargs['queryset'] = modelo._default_manager.filter(pk=ambito[db_field.name])
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def has_delete_permission(self, request, obj=None):
        ambito = ambito_programaciones(request)
        return (
            self.tiene_permiso(request, 'eliminar')
            and ambito is not None
            and (obj is None or all(getattr(obj, f'{campo}_id') == pk for campo, pk in ambito.items()))
        )
