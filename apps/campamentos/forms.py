from uuid import uuid4

from django import forms

from .models import FotoCampamento, LugarCampamento, Ruta
from .municipios import catalogo_municipios


class RutaForm(forms.ModelForm):
    class Meta:
        model = Ruta
        fields = ('nombre', 'descripcion', 'puntos')
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 3}),
            'puntos': forms.HiddenInput,
        }

    def clean_puntos(self):
        puntos = self.cleaned_data['puntos']
        if not isinstance(puntos, list) or len(puntos) < 2:
            raise forms.ValidationError('Marca al menos dos puntos distintos en el mapa.')
        for punto in puntos:
            if (
                not isinstance(punto, list) or len(punto) != 2
                or any(type(valor) not in (int, float) for valor in punto)
                or not (-90 <= punto[0] <= 90 and -180 <= punto[1] <= 180)
            ):
                raise forms.ValidationError('Hay un punto con coordenadas inválidas.')
        if all(punto == puntos[0] for punto in puntos):
            raise forms.ValidationError('Marca al menos dos puntos distintos en el mapa.')
        return puntos


class LugarCampamentoForm(forms.ModelForm):
    provincia = forms.ChoiceField(required=False)
    localidad = forms.ChoiceField(label='Municipio', required=False)
    instalaciones = forms.MultipleChoiceField(
        choices=[(nombre, nombre) for nombre in (
            'Aseos', 'Duchas', 'Agua potable', 'Cocina', 'Comedor',
            'Electricidad', 'Aparcamiento', 'Zona de acampada', 'Refugio',
        )],
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = LugarCampamento
        fields = ('nombre', 'provincia', 'localidad', 'latitud', 'longitud',
                  'instalaciones', 'otras_anotaciones')
        labels = {'otras_anotaciones': 'Otras instalaciones o anotaciones'}
        widgets = {
            'otras_anotaciones': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        provincias = catalogo_municipios()
        self.fields['provincia'].choices = [
            ('', 'Selecciona una provincia'),
            *((codigo, datos['nombre']) for codigo, datos in provincias.items()),
        ]
        provincia = self['provincia'].value()
        self.fields['localidad'].choices = [
            ('', 'Selecciona un municipio'),
            *provincias.get(provincia, {}).get('municipios', {}).items(),
        ]
        if not self.instance.localidad.startswith(provincia or ''):
            self.initial['localidad'] = ''
        opciones = {nombre.casefold(): nombre for nombre, _ in self.fields['instalaciones'].choices}
        conocidas, otras = [], []
        for instalacion in self.instance.instalaciones_listadas:
            nombre = opciones.get(instalacion.casefold())
            if nombre:
                conocidas.append(nombre)
            else:
                otras.append(instalacion)
        self.initial['instalaciones'] = conocidas
        self.initial['otras_anotaciones'] = '\n'.join(filter(None, [*otras, self.instance.otras_anotaciones]))

    def clean_instalaciones(self):
        return '\n'.join(self.cleaned_data['instalaciones'])


class FotoCampamentoForm(forms.ModelForm):
    FORMATOS = {'JPEG': 'jpg', 'PNG': 'png', 'WEBP': 'webp'}

    class Meta:
        model = FotoCampamento
        fields = ('imagen', 'descripcion')
        labels = {'imagen': 'Foto', 'descripcion': 'Descripción de la foto (opcional)'}
        widgets = {
            'imagen': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/jpeg,image/png,image/webp'}),
            'descripcion': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def clean_imagen(self):
        imagen = self.cleaned_data['imagen']
        extension = self.FORMATOS.get(imagen.image.format)
        if not extension:
            raise forms.ValidationError('Sube una imagen JPG, PNG o WebP.')
        if imagen.size > 10 * 1024 * 1024:
            raise forms.ValidationError('La foto no puede superar los 10 MB.')
        imagen.name = f'{uuid4().hex}.{extension}'
        return imagen

