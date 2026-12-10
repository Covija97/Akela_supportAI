from functools import partial

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .municipios import catalogo_municipios


class Ruta(models.Model):
    nombre = models.CharField(max_length=120)
    descripcion = models.TextField('descripción', blank=True)
    puntos = models.JSONField(default=list)

    def __str__(self):
        return self.nombre


class LugarCampamento(models.Model):
    nombre = models.CharField(max_length=120)
    ubicacion = models.CharField('dirección o municipio', max_length=260, blank=True)
    provincia = models.CharField(max_length=2, blank=True)
    localidad = models.CharField(max_length=5, blank=True)
    latitud = models.DecimalField(
        max_digits=9, decimal_places=6,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitud = models.DecimalField(
        max_digits=9, decimal_places=6,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )
    instalaciones = models.TextField(blank=True)
    otras_anotaciones = models.TextField(blank=True)

    @property
    def ubicacion_completa(self):
        provincia = catalogo_municipios().get(self.provincia, {})
        municipio = provincia.get('municipios', {}).get(self.localidad, '')
        return ', '.join(dict.fromkeys(filter(None, (municipio, provincia.get('nombre')))))

    @property
    def instalaciones_listadas(self):
        return [linea.strip() for linea in self.instalaciones.splitlines() if linea.strip()]

    def __str__(self):
        return self.nombre


class FotoCampamento(models.Model):
    lugar = models.ForeignKey(LugarCampamento, on_delete=models.CASCADE, related_name='fotos')
    imagen = models.ImageField(upload_to='media/campamentos/fotos/')
    descripcion = models.CharField('descripción', max_length=160, blank=True)


@receiver(post_delete, sender=FotoCampamento)
def borrar_archivo_de_foto(sender, instance, using, **kwargs):
    if instance.imagen:
        borrar_archivo = partial(instance.imagen.storage.delete, instance.imagen.name)
        transaction.on_commit(borrar_archivo, using=using, robust=True)
