from functools import lru_cache
from io import BytesIO
from shutil import which
from subprocess import TimeoutExpired, run

from django.contrib.staticfiles import finders
from django.utils import formats, translation
from fpdf import FPDF, FontFace
from fpdf.enums import MethodReturnValue
from PIL import Image


TAMANO_FUENTE = 11
ALTO_LINEA = 5
RELLENO_CELDA = 1.2
ALTO_ENCABEZADO = 35
MARGEN_SUPERIOR = 15
SEPARACION_FICHAS = 4
ANCHO_ETIQUETA_FICHA = 28
ANCHO_HORA_FICHA = 26


@lru_cache(maxsize=1)
def _fuentes_documento():
    buscar = which('fc-match')
    for familia, nombres in (
        ('Calibri', ('calibri.ttf', 'calibrib.ttf')),
        ('Carlito', ('Carlito-Regular.ttf', 'Carlito-Bold.ttf')),
    ):
        rutas = tuple(finders.find(f'fonts/{nombre}') for nombre in nombres)
        if all(rutas):
            return rutas
        if not buscar:
            continue
        coincidencias = []
        for estilo in ('Regular', 'Bold'):
            try:
                resultado = run(
                    [buscar, '-f', '%{family}\n%{file}', f'{familia}:style={estilo}'],
                    capture_output=True, text=True, timeout=2, check=False,
                )
            except (OSError, TimeoutExpired):
                break
            nombre, _, ruta = resultado.stdout.partition('\n')
            if resultado.returncode or familia not in nombre.split(',') or not ruta:
                break
            coincidencias.append(ruta)
        if len(coincidencias) == 2 and coincidencias[0] != coincidencias[1]:
            return tuple(coincidencias)
    return finders.find('fonts/CascadiaCode.ttf'), None


class DocumentoProgramacion(FPDF):
    def __init__(self, grupo, color, logos, diseno=None):
        super().__init__(orientation='P', unit='mm', format='A4')
        self.titulo_portada = diseno.titulo if diseno else 'Programación'
        self.tamano_fuente = diseno.tamano_fuente if diseno else TAMANO_FUENTE
        self.alto_linea = ALTO_LINEA * self.tamano_fuente / TAMANO_FUENTE
        self.alto_encabezado = diseno.alto_encabezado if diseno else ALTO_ENCABEZADO
        self.margen_superior = diseno.margen_superior if diseno else MARGEN_SUPERIOR
        self.numerar_paginas = diseno.numerar_paginas if diseno else True
        lateral = diseno.margen_lateral if diseno else 20
        self.logos_encabezado = []
        for datos in logos:
            with Image.open(BytesIO(datos)) as imagen:
                self.logos_encabezado.append((datos, imagen.width, imagen.height))
        inicio_contenido = self.margen_superior + (self.alto_encabezado + 4 if logos else 0)
        self.set_margins(lateral, inicio_contenido, lateral)
        self.set_auto_page_break(True, 17)
        self.alias_nb_pages()
        self.set_title(f'Programación · {grupo}')
        self.set_lang('es')
        self.set_draw_color(175, 175, 175)
        self.set_line_width(.2)
        self.tinte = color or (239, 239, 239)
        self.estilo_etiqueta = FontFace(emphasis='B', fill_color=self.tinte)
        self.set_fill_color(255)
        fuente, negrita = _fuentes_documento()
        self.add_font('Documento', fname=fuente)
        if negrita:
            self.add_font('Documento', style='B', fname=negrita)
        else:
            self.add_font('Documento', style='B', fname=fuente, variations={'wght': 700})

    def header(self):
        if not self.logos_encabezado:
            return
        ancho_celda = self.w / len(self.logos_encabezado)
        for indice, (datos, ancho_original, alto_original) in enumerate(self.logos_encabezado):
            escala = min(ancho_celda / ancho_original, self.alto_encabezado / alto_original)
            ancho = ancho_original * escala
            x = indice * ancho_celda + (ancho_celda - ancho) / 2
            self.image(
                BytesIO(datos), x=x, y=self.margen_superior, w=ancho, h=alto_original * escala,
            )

    def footer(self):
        if not self.numerar_paginas:
            return
        self.set_y(-13)
        self.set_font('Documento', size=self.tamano_fuente)
        self.cell(0, 5, f'Página {self.page_no()}/{{nb}}', align='R')

    def titulo(self, texto):
        self.set_font('Documento', 'B', self.tamano_fuente)
        self.multi_cell(0, 7, texto, new_x='LMARGIN', new_y='NEXT')
        self.set_font('Documento', size=self.tamano_fuente)

    def tabla(self, **opciones):
        return self.table(
            width=self.epw, line_height=self.alto_linea, padding=RELLENO_CELDA,
            text_align='LEFT', cell_fill_color=self.tinte, **opciones,
        )

    def alto_texto(self, ancho, texto):
        return self.multi_cell(
            ancho, self.alto_linea, texto, padding=RELLENO_CELDA,
            dry_run=True, output=MethodReturnValue.HEIGHT,
        )

    def bloque(self, texto, *, titulo=False):
        self.set_font('Documento', 'B' if titulo else '', self.tamano_fuente)
        if titulo:
            self.set_fill_color(*self.tinte)
        self.multi_cell(
            0, self.alto_linea, texto, border=1, fill=titulo, padding=RELLENO_CELDA,
            align='C' if titulo else 'L', new_x='LMARGIN', new_y='NEXT',
        )
        self.set_fill_color(255)


def _hora(ficha):
    hora = ficha['hora']
    if hora is None:
        return '—'
    return hora.strftime('%H:%M · %d/%m' if ficha['otro_dia'] else '%H:%M')


def _portada(pdf, programacion, primera_fecha, ultima_fecha):
    pdf.add_page()
    pdf.titulo(pdf.titulo_portada)
    curso = primera_fecha.year - (primera_fecha.month < 9)
    ronda = f'{curso}/{(curso + 1) % 100:02d}'
    fecha = primera_fecha.strftime('%d/%m/%Y')
    if primera_fecha.date() != ultima_fecha.date():
        fecha += f' – {ultima_fecha:%d/%m/%Y}'
    with pdf.tabla(col_widths=(27, 38, 29, 34), first_row_as_headings=False) as tabla:
        for datos in (
            ('Grupo scout', str(programacion.grupo), 'Ronda solar', ronda),
            ('Lugar', programacion.lugar, 'Fecha', fecha),
            ('Rama', str(programacion.rama), 'N.º de educandos', str(programacion.n_educandos)),
        ):
            fila = tabla.row()
            for etiqueta, valor in zip(datos[::2], datos[1::2]):
                fila.cell(etiqueta, style=pdf.estilo_etiqueta)
                fila.cell(valor)

    logo_estatico = programacion.grupo.logo_estatico
    ruta_logo = finders.find(logo_estatico) if logo_estatico else None
    asistentes = programacion.responsables_asistentes
    if ruta_logo:
        pdf.ln(3)
        with pdf.tabla(col_widths=(120, 50), headings_style=pdf.estilo_etiqueta) as tabla:
            tabla.row(('Responsables asistentes', 'Logo del grupo'))
            fila = tabla.row(min_height=23)
            fila.cell('\n'.join(asistentes[:5]) or '—')
            fila.cell(img=ruta_logo)
        if asistentes[5:]:
            pdf.bloque('\n'.join(asistentes[5:]))
    else:
        pdf.bloque('Responsables asistentes', titulo=True)
        pdf.bloque('\n'.join(asistentes) or '—')


def _horario(pdf, dia):
    pdf.add_page()
    titulo = f"Día {dia['numero']}"
    if dia['inicio']:
        fecha = formats.date_format(dia['inicio'], r'l j \d\e F')
        titulo += f' · {fecha}'
    pdf.titulo(titulo)
    with pdf.tabla(
        col_widths=(26, 105, 39), headings_style=pdf.estilo_etiqueta, cell_fill_mode='EVEN_ROWS',
    ) as tabla:
        tabla.row(('Hora', 'Actividad', 'Encargado'))
        for ficha in dia['fichas']:
            actividad = ficha['actividad']
            tabla.row((_hora(ficha), actividad.nombre, actividad.encargado or '—'))
        if not dia['fichas']:
            tabla.row().cell('No hay actividades guardadas para este día.', colspan=3)


def _fichas(pdf, fichas):
    pdf.add_page()
    ancho_materiales = pdf.epw - ANCHO_ETIQUETA_FICHA
    ancho_nombre = ancho_materiales - ANCHO_HORA_FICHA
    alto_linea_con_relleno = pdf.alto_linea + 2 * RELLENO_CELDA

    for ficha in fichas:
        actividad = ficha['actividad']
        hora = _hora(ficha)
        desarrollo = actividad.description or '—'
        materiales = actividad.materiales or '—'

        pdf.set_font('Documento', size=pdf.tamano_fuente)
        alto_cabecera = max(
            pdf.alto_texto(ancho_nombre, actividad.nombre),
            pdf.alto_texto(ANCHO_HORA_FICHA, hora),
        )
        alto_desarrollo = alto_linea_con_relleno + pdf.alto_texto(pdf.epw, desarrollo)
        alto_materiales = pdf.alto_texto(ancho_materiales, materiales)
        alto_ficha = alto_cabecera + alto_desarrollo + alto_materiales
        # Si la ficha ocupa varias páginas, mantener su cabecera con el inicio del desarrollo.
        alto_inicio = alto_cabecera + 2 * alto_linea_con_relleno
        if pdf.will_page_break(alto_ficha if alto_ficha <= pdf.eph else alto_inicio):
            pdf.add_page()

        with pdf.tabla(
            col_widths=(ANCHO_ETIQUETA_FICHA, ancho_nombre, ANCHO_HORA_FICHA),
            first_row_as_headings=False,
        ) as tabla:
            fila = tabla.row()
            fila.cell('Nombre', style=pdf.estilo_etiqueta)
            fila.cell(actividad.nombre)
            fila.cell(hora, align='R')

        pdf.bloque('Desarrollo', titulo=True)
        pdf.bloque(desarrollo)
        if alto_materiales > pdf.eph:
            if pdf.will_page_break(2 * alto_linea_con_relleno):
                pdf.add_page()
            pdf.bloque('Materiales', titulo=True)
            pdf.bloque(materiales)
        else:
            with pdf.tabla(
                col_widths=(ANCHO_ETIQUETA_FICHA, ancho_materiales), first_row_as_headings=False,
            ) as tabla:
                fila = tabla.row()
                fila.cell('Materiales', style=pdf.estilo_etiqueta)
                fila.cell(materiales)
        pdf.ln(SEPARACION_FICHAS)


def generar_programacion_pdf(programacion, dias, primera_fecha, ultima_fecha, color_rama, logos_encabezado=(), *, diseno=None):
    color = tuple(int(color_rama[i:i + 2], 16) for i in (1, 3, 5)) if color_rama else None
    tinte = tuple(round(canal * .2 + 255 * .8) for canal in color) if color else None
    if diseno and diseno.color_tablas:
        tinte = tuple(int(diseno.color_tablas[i:i + 2], 16) for i in (1, 3, 5))
    archivos_logo = []
    for logo in logos_encabezado:
        try:
            with logo.imagen.open('rb') as archivo:
                archivos_logo.append(archivo.read())
        except FileNotFoundError:
            continue
    pdf = DocumentoProgramacion(str(programacion.grupo), tinte, archivos_logo, diseno)
    with translation.override('es'):
        _portada(pdf, programacion, primera_fecha, ultima_fecha)
        for dia in dias:
            _horario(pdf, dia)
            if dia['fichas']:
                _fichas(pdf, dia['fichas'])
    return pdf.output()
