from django import forms
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm, UserCreationForm
from django.contrib.auth.models import User

from apps.grupo.models import grupo, rama

from .models import Perfil, PermisosRol, RolCuenta


class PermisosRolForm(forms.ModelForm):
    secciones_planificacion = (
        ('Programaciones', ('ver_programaciones', 'crear_programaciones',
                            'editar_programaciones', 'eliminar_programaciones', 'comentar_programaciones')),
        ('Actividades', ('ver_actividades', 'crear_actividades', 'editar_actividades')),
        ('Objetivos', ('ver_objetivos', 'crear_objetivos', 'editar_objetivos')),
    )

    class Meta:
        model = PermisosRol
        exclude = ('rol',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields['alcance_programaciones']
        campo.required = True
        campo.choices = [(alcance.value, alcance.label) for alcance in self.instance.alcances_disponibles]
        self.initial['alcance_programaciones'] = self.instance.alcance_efectivo

    def clean(self):
        datos = super().clean()
        for titulo, (permiso_ver, *permisos_edicion) in self.secciones_planificacion:
            if not datos.get(permiso_ver) and any(datos.get(campo) for campo in permisos_edicion):
                self.add_error(permiso_ver, f'Activa este permiso para permitir cambios en {titulo.lower()}.')
        return datos

    @property
    def secciones_visibles(self):
        secciones = (
            *self.secciones_planificacion,
            ('Rutas', ('crear_rutas', 'eliminar_rutas')),
            ('Lugares de campamento', ('eliminar_lugares_campamento',)),
        )
        return [(titulo, [self[campo] for campo in campos]) for titulo, campos in secciones]


class RolUsuarioForm(forms.ModelForm):
    rol = forms.ChoiceField(
        choices=RolCuenta.choices,
        initial=RolCuenta.RESPONSABLE,
    )
    grupo = forms.ModelChoiceField(
        queryset=grupo.objects.order_by('nombre'), required=False,
        help_text='Obligatorio salvo para cuentas de admin.',
    )
    rama = forms.ModelChoiceField(
        queryset=rama.objects.order_by('nombre'), required=False,
        help_text='Obligatoria salvo para cuentas de admin.',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        perfil = getattr(self.instance, 'perfil', None)
        if perfil:
            self.initial.setdefault('grupo', perfil.grupo_id)
            self.initial.setdefault('rama', perfil.rama_id)
            self.initial.setdefault('rol', perfil.rol)
        if self.instance.is_superuser:
            self.initial['rol'] = RolCuenta.ADMIN

    def clean(self):
        datos = super().clean()
        rol = datos.get('rol')
        if rol and rol != RolCuenta.ADMIN:
            if 'grupo' in datos and datos['grupo'] is None:
                self.add_error('grupo', 'Selecciona un grupo para este rol.')
            if 'rama' in datos and datos['rama'] is None:
                self.add_error('rama', 'Selecciona una rama para este rol.')
        return datos

    def save(self, commit=True):
        if 'rol' in self.cleaned_data and not self.fields['rol'].disabled:
            self.instance.is_staff = self.instance.is_superuser = self.cleaned_data['rol'] == RolCuenta.ADMIN
        return super().save(commit=commit)

    def guardar_perfil(self):
        rol_actual = RolCuenta.ADMIN if self.instance.is_superuser else RolCuenta.RESPONSABLE
        Perfil.objects.update_or_create(
            user=self.instance,
            defaults={
                'rol': self.cleaned_data.get('rol', rol_actual),
                'grupo': self.cleaned_data['grupo'],
                'rama': self.cleaned_data['rama'],
            },
        )

class AltaUsuarioForm(RolUsuarioForm, AdminUserCreationForm):
    pass


class CambioUsuarioForm(RolUsuarioForm, UserChangeForm):
    pass


class NuevoUsuarioForm(RolUsuarioForm, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        fields = ('username', 'first_name', 'last_name', 'email')


class EditarUsuarioForm(RolUsuarioForm):
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'is_active')
        help_texts = {
            'username': 'Usa hasta 150 caracteres. Se admiten letras, números y los símbolos @ . + - _.',
            'is_active': 'Desmarca esta opción para impedir que el usuario inicie sesión.',
        }

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username__iexact=username).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Ese nombre de usuario ya está en uso.')
        return username


