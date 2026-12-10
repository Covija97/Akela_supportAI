from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from apps.usuario.forms import AltaUsuarioForm, CambioUsuarioForm
from apps.usuario.models import RolCuenta


class AkelaUserAdmin(UserAdmin):
    add_form = AltaUsuarioForm
    form = CambioUsuarioForm
    add_fieldsets = UserAdmin.add_fieldsets + (('Acceso', {'fields': ('rol', 'grupo', 'rama')}),)
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Datos personales', {'fields': ('first_name', 'last_name', 'email')}),
        ('Acceso', {'fields': ('rol', 'is_active')}),
        ('Grupo scout', {'fields': ('grupo', 'rama')}),
        ('Fechas', {'fields': ('last_login', 'date_joined')}),
    )
    list_display = ('username', 'email', 'first_name', 'last_name', 'rol_cuenta', 'is_active')
    list_filter = ('perfil__rol', 'is_active')
    list_select_related = ('perfil',)

    @admin.display(description='Rol', ordering='is_superuser')
    def rol_cuenta(self, obj):
        if obj.is_superuser:
            return RolCuenta.ADMIN.label
        perfil = getattr(obj, 'perfil', None)
        return perfil.get_rol_display() if perfil else RolCuenta.RESPONSABLE.label

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        form.guardar_perfil()

    def get_readonly_fields(self, request, obj=None):
        if obj == request.user:
            return ('rol', 'rol_cuenta', 'is_active')
        return super().get_readonly_fields(request, obj)

    def get_fieldsets(self, request, obj=None):
        if obj == request.user:
            return tuple(
                (name, {'fields': ('rol_cuenta', 'is_active')}) if name == 'Acceso'
                else (name, options)
                for name, options in self.fieldsets
            )
        return super().get_fieldsets(request, obj)

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser and obj != request.user

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop('delete_selected', None)
        return actions


admin.site.unregister(User)
admin.site.register(User, AkelaUserAdmin)
