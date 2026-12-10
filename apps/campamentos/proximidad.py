from itertools import pairwise
from math import cos, hypot, radians


RADIO_TIERRA_KM = 6371.0088
RADIO_RUTAS_CERCANAS_KM = 10


def _distancia_al_tramo(inicio, fin):
    x, y = inicio
    dx, dy = fin[0] - x, fin[1] - y
    longitud_cuadrada = dx * dx + dy * dy
    if not longitud_cuadrada:
        return hypot(x, y)
    fraccion = max(0, min(1, -(x * dx + y * dy) / longitud_cuadrada))
    return hypot(x + fraccion * dx, y + fraccion * dy)


def rutas_cercanas(latitud, longitud, rutas):
    # Proyección local en kilómetros, centrada en el campamento.
    escala_latitud = RADIO_TIERRA_KM * radians(1)
    escala_longitud = escala_latitud * cos(radians(latitud))
    cercanas = []
    for ruta in rutas:
        distancia = float('inf')
        for (lat_a, lon_a), (lat_b, lon_b) in pairwise(ruta.puntos):
            delta_a = (lon_a - longitud + 180) % 360 - 180
            delta_b = (lon_b - longitud + 180) % 360 - 180
            if abs(delta_a - delta_b) > 180:
                # Mantener el tramo continuo cuando cruza el meridiano opuesto.
                if delta_a < delta_b:
                    delta_a += 360
                else:
                    delta_b += 360
            inicio = (delta_a * escala_longitud, (lat_a - latitud) * escala_latitud)
            fin = (delta_b * escala_longitud, (lat_b - latitud) * escala_latitud)
            distancia = min(distancia, _distancia_al_tramo(inicio, fin))
        if distancia <= RADIO_RUTAS_CERCANAS_KM:
            cercanas.append((ruta, distancia))
    return sorted(cercanas, key=lambda cercana: cercana[1])
