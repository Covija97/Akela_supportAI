from collections import Counter
from datetime import datetime

from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.templatetags.static import static

from apps.grupo.models import color_hexadecimal
from apps.planificacion import models


class ActividadCatalogoForm(forms.ModelForm):
    class Meta:
        model = models.actividad
        fields = ('nombre', 'descripcion', 'materiales', 'duracion', 'objetivo')
        labels = {
            'nombre': 'Nombre de la actividad',
            'descripcion': 'Descripción',
            'duracion': 'Duración',
            'objetivo': 'Objetivos asociados',
        }
        help_texts = {'duracion': 'Usa HH:MM:SS. Por ejemplo, 00:45:00 para 45 minutos.'}
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 3}),
            'materiales': forms.Textarea(attrs={'rows': 3}),
            'objetivo': forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields['objetivo']
        campo.queryset = campo.queryset.order_by('nombre', 'pk')


class ObjetivoCatalogoForm(forms.ModelForm):
    class Meta:
        model = models.objetivo
        fields = ('nombre',)
        labels = {'nombre': 'Nombre del objetivo'}


class SelectorGrupo(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        opcion = super().create_option(name, value, label, selected, index, subindex, attrs)
        if value and value.instance.logo_estatico:
            opcion['attrs']['data-logo'] = static(value.instance.logo_estatico)
        return opcion


class SelectorRama(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        opcion = super().create_option(name, value, label, selected, index, subindex, attrs)
        if value and color_hexadecimal.regex.fullmatch(value.instance.color):
            opcion['attrs']['data-color'] = value.instance.color
        return opcion


class ComentarioActividadForm(forms.ModelForm):
    class Meta:
        model = models.ComentarioActividad
        fields = ('texto',)
        labels = {'texto': 'Tu comentario'}
        widgets = {'texto': forms.Textarea(attrs={'class': 'form-control', 'rows': 2})}


class ProgramacionDocumentoForm(forms.ModelForm):
    dias_adicionales = forms.JSONField(required=False, widget=forms.HiddenInput)
    responsables_asistentes = forms.CharField(
        label='Responsables asistentes',
        required=False,
        widget=forms.Textarea(attrs={'rows': 4}),
        help_text='Escribe un nombre por línea. Podrás elegirlos como encargados de las actividades.',
    )

    class Meta:
        model = models.programacion
        fields = ('fecha_hora', 'grupo', 'rama', 'lugar', 'n_educandos')
        widgets = {
            'fecha_hora': forms.DateTimeInput(
                attrs={'type': 'datetime-local', 'class': 'form-control form-control-sm w-auto'},
                format='%Y-%m-%dT%H:%M'
            ),
            'grupo': SelectorGrupo(
                attrs={'class': 'form-select',}
            ),
            'rama': SelectorRama(
                attrs={'class': 'form-select',}
            ),
            'lugar': forms.TextInput(
                attrs={'class': 'form-control','placeholder': 'Introduce el lugar',}
            ),
            'n_educandos': forms.NumberInput(
                attrs={'class': 'form-control',}
            ),
        }

    def clean(self):
        datos = super().clean()
        inicio = datos.get('fecha_hora')
        dias = datos.get('dias_adicionales', self.instance.dias_adicionales)
        if inicio and dias and inicio.date().isoformat() >= dias[0][:10]:
            self.add_error('fecha_hora', 'El primer día debe ser anterior a los días siguientes.')
        return datos


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial['dias_adicionales'] = self.instance.dias_adicionales
        self.initial['responsables_asistentes'] = '\n'.join(self.instance.responsables_asistentes)

    def responsables_para_mostrar(self):
        campo = self['responsables_asistentes']
        texto = campo.data if self.is_bound and campo.data is not None else campo.initial
        responsables = {}
        for linea in texto.splitlines():
            nombre = linea.strip()
            if nombre:
                responsables.setdefault(nombre.lower(), nombre)
        return list(responsables.values())

    def clean_responsables_asistentes(self):
        responsables = self.responsables_para_mostrar()
        maximo = models.programacionActividad._meta.get_field('encargado').max_length
        if any(len(nombre) > maximo for nombre in responsables):
            raise forms.ValidationError(f'Cada nombre puede tener hasta {maximo} caracteres.')
        return responsables

    def dias_para_mostrar(self):
        if not self.is_bound:
            return self.initial['dias_adicionales']
        try:
            dias = self.fields['dias_adicionales'].to_python(self['dias_adicionales'].data)
        except forms.ValidationError:
            return []
        if dias is None:
            return self.initial['dias_adicionales']
        return dias if isinstance(dias, list) and all(isinstance(dia, str) for dia in dias) else []

    def clean_dias_adicionales(self):
        dias = self.cleaned_data['dias_adicionales']
        if dias is None:
            return self.instance.dias_adicionales
        if not isinstance(dias, list) or not all(isinstance(dia, str) for dia in dias):
            raise forms.ValidationError('Introduce la fecha y hora de cada día.')

        normalizados = []
        for dia in dias:
            try:
                fecha = datetime.strptime(dia, '%Y-%m-%dT%H:%M')
            except ValueError as exc:
                raise forms.ValidationError('Introduce la fecha y hora de cada día.') from exc
            if normalizados and fecha.date() <= normalizados[-1].date():
                raise forms.ValidationError('Los días deben tener fechas distintas y estar en orden.')
            normalizados.append(fecha)
        return [fecha.isoformat(timespec='minutes') for fecha in normalizados]

    def save(self, commit=True):
        self.instance.dias_adicionales = self.cleaned_data['dias_adicionales']
        self.instance.responsables_asistentes = self.cleaned_data['responsables_asistentes']
        return super().save(commit=commit)


class ActividadDocumentoForm(forms.ModelForm):
    class Meta:
        model = models.programacionActividad
        fields = ('dia', 'nombre', 'encargado', 'description', 'materiales', 'duracion')
        labels = {'duracion': 'Duración'}
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'materiales': forms.Textarea(attrs={'rows': 2}),
        }
    dia = forms.IntegerField(required=False, min_value=0, initial=0, widget=forms.HiddenInput)
    encargado = forms.ChoiceField(
        required=False,
        widget=forms.Select(attrs={'data-encargado': ''}),
        error_messages={'invalid_choice': 'Elige un encargado de la lista de responsables asistentes.'},
    )

    def __init__(self, *args, responsables=(), responsables_anteriores=(), **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields['encargado']
        opciones = [('', 'Sin asignar'), *((nombre, nombre) for nombre in responsables)]
        anterior = self.instance.encargado
        # Conserva asignaciones escritas antes de que existiera la lista de asistentes.
        if anterior and anterior not in responsables_anteriores:
            campo.widget.attrs['data-encargado-anterior'] = anterior
            if anterior not in responsables:
                opciones.append((anterior, f'{anterior} (asignación anterior)'))
        campo.choices = opciones

    def clean_dia(self):
        dia = self.cleaned_data['dia']
        return self.instance.dia if dia is None else dia

    def clean_encargado(self):
        if self.add_prefix('encargado') not in self.data:
            return self.fields['encargado'].clean(self.instance.encargado)
        return self.cleaned_data['encargado']

    def has_changed(self):
        if self.instance.pk is None:
            return any(campo != 'dia' for campo in self.changed_data)
        return super().has_changed()


class ActividadesEnOrdenDeLista(BaseInlineFormSet):
    def __init__(self, *args, total_dias=1, **kwargs):
        super().__init__(*args, **kwargs)
        self.total_dias = total_dias

    def clean(self):
        super().clean()
        if any(self.errors):
            return

        actividades = (
            form for form in self.forms
            if form.cleaned_data and not self._should_delete_form(form)
        )
        posiciones = Counter()
        for form in actividades:
            dia = form.cleaned_data['dia']
            if dia >= self.total_dias:
                form.add_error('dia', 'Selecciona un día disponible para esta actividad.')
                continue
            posiciones[dia] += 1
            posicion = posiciones[dia]
            if form.instance.orden != posicion:
                form.instance.orden = posicion
                # El formset solo guarda las instancias que han cambiado.
                form.changed_data.append('orden')

actividadDocumentoFormSet = inlineformset_factory(
    models.programacion,
    models.programacionActividad,
    form=ActividadDocumentoForm,
    formset=ActividadesEnOrdenDeLista,
    extra=1,
    can_delete=True,
)


class DisenoPDFForm(forms.ModelForm):
    titulo = forms.CharField(label='Título de la portada', max_length=100, widget=forms.Textarea(attrs={'rows': 1, 'class': 'pdf-editor-titulo pdf-editor-titulo-editable', 'data-pdf-titulo': ''}))
    tamano_fuente = forms.IntegerField(label='Tamaño de letra (pt)', min_value=9, max_value=14, widget=forms.NumberInput(attrs={'type': 'range'}))
    margen_lateral = forms.IntegerField(label='Margen lateral (mm)', min_value=10, max_value=30, widget=forms.NumberInput(attrs={'type': 'range'}))
    margen_superior = forms.IntegerField(label='Margen superior (mm)', min_value=0, max_value=30, widget=forms.NumberInput(attrs={'type': 'range'}))
    alto_encabezado = forms.IntegerField(label='Altura del encabezado (mm)', min_value=10, max_value=55, widget=forms.NumberInput(attrs={'type': 'range'}))
    color_tablas = forms.CharField(
        label='Color de las tablas', required=False, validators=[color_hexadecimal],
        help_text='Puedes elegir un color o pegar su código hexadecimal.',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Color de la rama'}),

    )

    class Meta:
        model = models.DisenoPDF
        widgets = {'numerar_paginas': forms.CheckboxInput(attrs={'class': 'form-check-input'})}
        fields = (
            'titulo', 'tamano_fuente', 'margen_lateral', 'margen_superior',
            'alto_encabezado', 'color_tablas', 'numerar_paginas',
        )
