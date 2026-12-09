"""Estructuras comunes del módulo de reportes.

Un reporte produce un `Resultado`: unas tarjetas (KPI), uno o varios gráficos y
una tabla (columnas + filas). La web lo dibuja interactivo; el motor de
exportación lo convierte en Excel, CSV, PDF o Word.

Este archivo no usa Django a propósito: son solo datos. Así se puede probar el
motor de exportación sin levantar la base.
"""

from dataclasses import dataclass, field

# Tipos de columna (deciden cómo se alinea y se formatea en la tabla).
TEXTO = "texto"
NUMERO = "numero"
PORCENTAJE = "porcentaje"
FECHA = "fecha"
DURACION = "duracion"  # minutos → "2 h 15 min"

# Tipos de gráfico que sabe dibujar `graficos.py`.
BARRAS = "barras"
BARRAS_APILADAS = "barras_apiladas"
LINEAS = "lineas"
PASTEL = "pastel"
DONA = "dona"
HEATMAP = "heatmap"
# Añadidos para el tablero ejecutivo y el pronóstico.
BARRAS_H = "barras_h"  # barras horizontales con valor y porcentaje (ranking)
AREA = "area"  # línea con relleno degradado; admite línea de referencia
MEDIDOR = "medidor"  # arco de porcentaje (gauge) para un solo valor

# Cómo se formatean los valores de un gráfico en las etiquetas.
F_NUMERO = "numero"
F_PORCENTAJE = "porcentaje"
F_HORAS = "horas"
F_MINUTOS = "minutos"


@dataclass
class Columna:
    """Una columna de la tabla. `ancho` reparte el espacio en el PDF."""

    clave: str
    titulo: str
    tipo: str = TEXTO
    ancho: float = 1.0


@dataclass
class Grafico:
    """Un gráfico listo para dibujar.

    Para barras/líneas/pastel: `etiquetas` (eje X o porciones) y `series`
    (`[{"nombre": str, "datos": [float, ...], "color": "#rrggbb"|None}]`).
    Para heatmap: `filas`, `columnas` y `matriz` (lista de filas de números).
    """

    tipo: str
    titulo: str
    etiquetas: list[str] = field(default_factory=list)
    series: list[dict] = field(default_factory=list)
    filas: list[str] = field(default_factory=list)
    columnas: list[str] = field(default_factory=list)
    matriz: list[list[float]] = field(default_factory=list)
    # Pista para la web sobre el tamaño (1 = media fila, 2 = fila completa).
    ancho: int = 1
    # ── Extras opcionales (el render antiguo los ignora) ──
    subtitulo: str = ""
    # Cómo se escriben los valores: numero, porcentaje, horas, minutos.
    formato: str = F_NUMERO
    # Línea horizontal de referencia (aforo, meta, umbral). None = sin línea.
    referencia: float | None = None
    etiqueta_referencia: str = ""
    # Fija el tope del eje (por ejemplo 100 en un gráfico de porcentajes).
    maximo: float | None = None
    # Escala de color del heatmap: "azul" (por defecto) o "semaforo".
    escala: str = "azul"
    # Textos que acompañan a cada etiqueta en barras horizontales.
    detalles: list[str] = field(default_factory=list)


@dataclass
class KPI:
    """Una tarjeta de resumen.

    Los campos extra son opcionales: un KPI clásico `KPI("Equipos", "12", "info")`
    sigue funcionando igual y la web lo dibuja sin adornos.
    """

    etiqueta: str
    valor: str
    tono: str = "neutro"  # exito, aviso, peligro, info, marca, neutro
    ayuda: str = ""
    # ── Extras opcionales ──
    unidad: str = ""  # "%", "hrs", "min" — se dibuja pequeño junto al valor
    detalle: str = ""  # línea de apoyo bajo el valor
    contexto: str = ""  # segunda línea, más tenue
    # Variación respecto al periodo anterior, en puntos porcentuales (+/-).
    tendencia: float | None = None
    tendencia_etiqueta: str = ""  # "vs. periodo anterior"
    # Si se quiere que subir sea malo (retrasos, fallas), poner False.
    subir_es_bueno: bool = True
    progreso: float | None = None  # 0–100: dibuja una barra bajo la tarjeta
    icono: str = ""  # clave de icono para la web
    insignia: str = ""  # etiqueta corta: "Estable", "Crítico"


@dataclass
class Resultado:
    """Lo que devuelve cada reporte."""

    columnas: list[Columna] = field(default_factory=list)
    filas: list[list] = field(default_factory=list)
    graficos: list[Grafico] = field(default_factory=list)
    kpis: list[KPI] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.filas)


# Paleta categórica de la FICCT (azul del logo primero), para web y gráficos.
PALETA = [
    "#0969c3",  # azul FICCT
    "#22A34A",  # verde
    "#F89000",  # oro
    "#E3001B",  # rojo FICCT
    "#8E44AD",  # morado
    "#16A6A6",  # teal
    "#E86A17",  # naranja
    "#7F8C8D",  # gris
    "#2F7DE1",  # azul claro
    "#B5179E",  # magenta
]


def color(indice: int) -> str:
    return PALETA[indice % len(PALETA)]


def serie(nombre: str, datos: list, color_hex: str | None = None) -> dict:
    return {"nombre": nombre, "datos": list(datos), "color": color_hex}


# ── Ayudas para el tablero ejecutivo ────────────────────


def variacion(actual: float, anterior: float) -> float | None:
    """Variación porcentual entre dos periodos. None si no hay base de comparación."""
    if anterior in (0, None):
        return None if not actual else 100.0
    return round(100 * (actual - anterior) / anterior, 1)


def tono_umbral(valor: float, bueno: float, aviso: float, invertido: bool = False) -> str:
    """Devuelve el tono según dónde cae el valor.

    Normal (más es mejor): >= bueno → éxito, >= aviso → aviso, si no peligro.
    Invertido (más es peor, p. ej. retrasos): <= bueno → éxito, <= aviso → aviso.
    """
    if invertido:
        if valor <= bueno:
            return "exito"
        return "aviso" if valor <= aviso else "peligro"
    if valor >= bueno:
        return "exito"
    return "aviso" if valor >= aviso else "peligro"


def nivel_riesgo(porcentaje: float) -> tuple[str, str]:
    """(etiqueta, tono) del nivel de saturación de un laboratorio."""
    if porcentaje >= 90:
        return "Crítico", "peligro"
    if porcentaje >= 75:
        return "Alto", "aviso"
    if porcentaje >= 45:
        return "Moderado", "info"
    return "Bajo", "exito"
