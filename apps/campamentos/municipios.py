import json
from functools import cache
from pathlib import Path


@cache
def catalogo_municipios():
    # Datos del INE a 1 de enero de 2026, distribuidos por CodeForSpain.
    ruta = Path(__file__).parent / 'static' / 'campamentos' / 'municipios_ine.json'
    return json.loads(ruta.read_text(encoding='utf-8'))
