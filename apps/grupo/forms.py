from uuid import uuid4

from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory

from .models import Encabezado, LogoEncabezado, grupo


class SelectorColorOpcional(forms.MultiWidget):
    template_name = 'widgets/color_opcional.html'
    use_fieldset = False

    class Media:
        js = ('js/panoleta.js',)

    def __init__(self):
        super().__init__((
            forms.TextInput(attrs={'type': 'color'}),
            forms.CheckboxInput(),
        ))

    def decompress(self, value):
        return [value.lower() if value else '#000000', not value]

    def id_for_label(self, id_):
        return f'{id_}_0' if id_ else ''

    def value_from_datadict(self, data, files, name):
        if name in data and f'{name}_0' not in data:
            return data[name]
        color, sin_color = super().value_from_datadict(data, files, name)
        return '' if sin_color else color


class GrupoForm(forms.ModelForm):
    encabezado = forms.ModelChoiceField(
        queryset=Encabezado.objects.order_by('nombre', 'pk'), required=False,
        empty_label='Sin encabezado', help_text='Se usa en los PDF de las programaciones del grupo.',
    )

    class Meta:
        model = grupo
        fields = ('nombre', 'imagen', 'color_principal', 'color_secundario', 'color_terciario', 'encabezado')
        widgets = {
            'color_principal': SelectorColorOpcional,
            'color_secundario': SelectorColorOpcional,
            'color_terciario': SelectorColorOpcional,
        }


class EncabezadoForm(forms.ModelForm):
    class Meta:
        model = Encabezado
        fields = ('nombre',)
        widgets = {'nombre': forms.TextInput(attrs={'class': 'form-control'})}


class LogoEncabezadoForm(forms.ModelForm):
    FORMATOS = {'PNG': 'png', 'JPEG': 'jpg', 'WEBP': 'webp'}

    class Meta:
        model = LogoEncabezado
        fields = ('imagen', 'descripcion')
        widgets = {
            'imagen': forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/png,image/jpeg,image/webp'}),
            'descripcion': forms.TextInput(attrs={'class': 'form-control'}),
        }

    def clean_imagen(self):
        imagen = self.cleaned_data['imagen']
        if not self.files.get(self.add_prefix('imagen')):
            return imagen
        extension = self.FORMATOS.get(imagen.image.format)
        if not extension:
            raise forms.ValidationError('Sube una imagen PNG, JPG o WebP.')
        if imagen.size > 5 * 1024 * 1024:
            raise forms.ValidationError('Cada logo puede pesar hasta 5 MB.')
        imagen.name = f'{uuid4().hex}.{extension}'
        return imagen


class LogosOrdenados(BaseInlineFormSet):
    ordering_widget = forms.NumberInput(attrs={'class': 'form-control', 'min': 1})


LogosEncabezadoFormSet = inlineformset_factory(
    Encabezado, LogoEncabezado, form=LogoEncabezadoForm, formset=LogosOrdenados,
    extra=0, min_num=1, validate_min=True, max_num=8, validate_max=True,
    can_order=True, can_delete=True,
)
