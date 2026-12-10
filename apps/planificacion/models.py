from django.conf import settings
from django.db import models
from datetime import timedelta
from django import forms

from apps.grupo.models import grupo, rama

# Create your models here
class objetivo(models.Model):
    nombre = models.CharField(max_length=64)

    def __str__(self):
        return self.nombre

class actividad(models.Model):
    nombre = models.CharField(max_length=64)
    descripcion = models.CharField(max_length=255)
    materiales = models.TextField(blank=True)
    duracion = models.DurationField(default=timedelta(hours=1))
    objetivo = models.ManyToManyField(objetivo, blank=True, related_name="actividades")

    def __str__(self):
        return self.nombre

class programacion(models.Model):
    fecha_hora = models.DateTimeField()
    dias_adicionales = models.JSONField(default=list, blank=True, editable=False)
    responsables_asistentes = models.JSONField(default=list, blank=True, editable=False)
    grupo = models.ForeignKey(grupo, on_delete=models.CASCADE)
    rama = models.ForeignKey(rama, on_delete=models.CASCADE)
    lugar = models.CharField(max_length=128)
    n_educandos = models.IntegerField()

    def __str__(self):
        return f"{self.grupo}_{self.rama}_{self.fecha_hora.strftime('%Y-%m-%d_%H%M')}"

class programacionActividad(models.Model):
    programacion = models.ForeignKey(programacion, on_delete=models.CASCADE, related_name='actividades')
    dia = models.PositiveIntegerField(default=0)
    orden = models.IntegerField()
    nombre = models.CharField(max_length=128)
    encargado = models.CharField(max_length=128, blank=True)
    description = models.TextField('desarrollo', blank=True)
    materiales = models.TextField(blank=True)
    duracion = models.DurationField(default=timedelta(hours=1))

    def __str__(self):
        return f"{self.programacion}-{self.nombre}"

    class Meta:
        ordering = ['dia', 'orden', 'pk']


class ComentarioActividad(models.Model):
    actividad = models.ForeignKey(programacionActividad, on_delete=models.CASCADE, related_name='comentarios')
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    texto = models.TextField(max_length=2000)
    creado = models.DateTimeField(auto_now_add=True)
    corregido_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['creado', 'pk']

