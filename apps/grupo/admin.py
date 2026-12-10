from django.contrib import admin
from apps.grupo import models
from apps.grupo.forms import GrupoForm

# Register your models here.
@admin.register(models.grupo)
class grupoAdmin(admin.ModelAdmin):
    form = GrupoForm
    list_display = ('nombre', 'color_principal', 'color_secundario', 'color_terciario')
    search_fields = ('nombre',)
    fieldsets = (
        (None, {'fields': ('nombre', 'imagen')}),
        ('Pañoleta', {'fields': ('color_principal', 'color_secundario', 'color_terciario')}),
    )

    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

@admin.register(models.rama)
class ramaAdmin(admin.ModelAdmin):
    pass
