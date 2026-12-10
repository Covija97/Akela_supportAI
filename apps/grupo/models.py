from functools import partial

from django.core.validators import RegexValidator
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver


color_hexadecimal = RegexValidator(r'^#[0-9A-Fa-f]{6}\Z', 'Introduce un color en formato #RRGGBB.')


class Encabezado(models.Model):
    nombre = models.CharField(max_length=100)

    def __str__(self):
        return self.nombre


class LogoEncabezado(models.Model):
    encabezado = models.ForeignKey(Encabezado, related_name='logos', on_delete=models.CASCADE)
    imagen = models.ImageField(upload_to='media/grupos/encabezados/')
    descripcion = models.CharField('texto alternativo', max_length=100, blank=True)
    orden = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ('orden', 'pk')


@receiver(post_delete, sender=LogoEncabezado)
def borrar_archivo_logo(sender, instance, using, **kwargs):
    if instance.imagen:
        borrar = partial(instance.imagen.storage.delete, instance.imagen.name)
        transaction.on_commit(borrar, using=using, robust=True)


class grupo(models.Model):
    nombre = models.CharField(max_length=64)
    imagen = models.ImageField(null=True, blank=True, upload_to="static/imagenes/logosGrupos/")
    color_principal = models.CharField('color principal de la pañoleta', max_length=7, blank=True, validators=[color_hexadecimal])
    color_secundario = models.CharField('color secundario de la pañoleta', max_length=7, blank=True, validators=[color_hexadecimal])
    color_terciario = models.CharField('tercer color de la pañoleta', max_length=7, blank=True, validators=[color_hexadecimal])
    encabezado = models.ForeignKey(Encabezado, on_delete=models.SET_NULL, null=True, blank=True)

    @property
    def logo_estatico(self):
        return self.imagen.name.removeprefix('static/') if self.imagen else ''

    @property
    def colores_panoleta(self):
        return tuple(filter(None, (self.color_principal, self.color_secundario, self.color_terciario)))

    @property
    def colores_pastilla(self):
        fondo = self.color_principal
        if not fondo or not color_hexadecimal.regex.fullmatch(fondo):
            return None

        canales = [int(fondo[indice:indice + 2], 16) / 255 for indice in (1, 3, 5)]
        lineales = [
            canal / 12.92 if canal <= 0.04045 else ((canal + 0.055) / 1.055) ** 2.4
            for canal in canales
        ]
        luminancia = sum(canal * peso for canal, peso in zip(lineales, (0.2126, 0.7152, 0.0722)))
        # Choose the foreground with the higher WCAG contrast ratio.
        return fondo, '#000000' if luminancia >= 0.17913 else '#FFFFFF'

    def __str__(self):
        return self.nombre

class rama(models.Model):
    nombre = models.CharField(max_length=16)
    color = models.CharField(max_length=7)

    def __str__(self):
        return self.nombre
