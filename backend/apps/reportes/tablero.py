"""Tablero Ejecutivo: la portada del módulo de reportes.

A diferencia de un reporte suelto, aquí se cruzan varias fuentes (horarios,
reservas, asistencia, inventario, marcaciones y bitácora) para responder de un
vistazo cómo está funcionando el parque de laboratorios.

Todas las tarjetas se comparan contra el periodo inmediatamente anterior del
mismo largo, así que siempre muestran si la cosa mejoró o empeoró.

Tiene su propio endpoint `/reportes/tablero/` y no entra en el catálogo.
"""

from datetime import date, timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.utils import timezone

from apps.asistencia.models import EstadoSolicitud, SolicitudAsistencia
from apps.bitacora.models import EntradaBitacora, TipoEntrada
from apps.laboratorios.models import ElementoLaboratorio, EstadoElemento, Laboratorio
from apps.planificacion.models import (
    BloqueReserva,
    EstadoReserva,
    Horario,
    PeriodoAcademico,
    Reserva,
)

from .base import (
    AREA,
    BARRAS,
    BARRAS_H,
    DONA,
    F_HORAS,
    F_PORCENTAJE,
    HEATMAP,
    KPI,
    LINEAS,
    NUMERO,
    PORCENTAJE,
    TEXTO,
    Columna,
    Grafico,
    Resultado,
    color,
    serie,
    tono_umbral,
    variacion,
)
from .consulta import Filtros

# Franja en la que los laboratorios están disponibles.
HORA_ABRE = 7
HORA_CIERRA = 22
HORAS = list(range(HORA_ABRE, HORA_CIERRA))  # 07..21 → 15 franjas de una hora
# Lunes a sábado: el domingo no se cuenta como día disponible.
DIAS = [1, 2, 3, 4, 5, 6]
NOMBRE_DIA = {1: "Lunes", 2: "Martes", 3: "Miércoles", 4: "Jueves", 5: "Viernes", 6: "Sábado"}
DIA_CORTO = {1: "Lun", 2: "Mar", 3: "Mié", 4: "Jue", 5: "Vie", 6: "Sáb"}
_MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


# ── Utilidades de rango ─────────────────────────────────


def _rango(f: Filtros) -> tuple[date, date]:
    """El rango pedido, o los últimos 30 días si no se indicó nada."""
    hoy = timezone.localdate()
    hasta = f.hasta or hoy
    desde = f.desde or (hasta - timedelta(days=29))
    if desde > hasta:
        desde, hasta = hasta, desde
    return desde, hasta


def _anterior(desde: date, hasta: date) -> tuple[date, date]:
    """El periodo inmediatamente anterior, del mismo largo."""
    largo = (hasta - desde).days + 1
    fin = desde - timedelta(days=1)
    return fin - timedelta(days=largo - 1), fin


def _ocurrencias(desde: date, hasta: date) -> dict[int, int]:
    """Cuántas veces cae cada día de la semana dentro del rango (1=lunes)."""
    conteo = dict.fromkeys(range(1, 8), 0)
    dia = desde
    while dia <= hasta:
        conteo[dia.isoweekday()] += 1
        dia += timedelta(days=1)
    return conteo


def _duracion_horas(inicio, fin) -> float:
    """Horas entre dos `time` (o dos datetime) del mismo día."""
    minutos = (fin.hour * 60 + fin.minute) - (inicio.hour * 60 + inicio.minute)
    return max(minutos, 0) / 60


# ── Consultas base ──────────────────────────────────────


def _laboratorios(f: Filtros):
    qs = Laboratorio.objects.filter(activo=True)
    if f.laboratorio:
        qs = qs.filter(pk=f.laboratorio)
    return qs


def _horarios(f: Filtros, labs):
    """Clases vigentes del periodo académico activo (o del periodo filtrado)."""
    qs = Horario.objects.filter(activo=True, laboratorio__in=labs)
    if f.periodo:
        qs = qs.filter(periodo_id=f.periodo)
    else:
        vigente = PeriodoAcademico.objects.filter(vigente=True).order_by("-fecha_inicio").first()
        if vigente:
            qs = qs.filter(periodo=vigente)
    return qs


def _bloques(labs, desde: date, hasta: date):
    """Bloques de reserva que ocupan laboratorio dentro del rango."""
    return BloqueReserva.objects.filter(
        activo=True,
        laboratorio__in=labs,
        inicio__date__gte=desde,
        inicio__date__lte=hasta,
    ).select_related("laboratorio")


def _horas_usadas(f: Filtros, labs, desde: date, hasta: date) -> dict:
    """Horas de clase y de reserva consumidas en el rango, y el total disponible."""
    ocurr = _ocurrencias(desde, hasta)

    horas_clase = 0.0
    clase_por_lab: dict[int, float] = {}
    for h in _horarios(f, labs).values("laboratorio_id", "dia_semana", "hora_inicio", "hora_fin"):
        veces = ocurr.get(h["dia_semana"], 0)
        if not veces:
            continue
        horas = _duracion_horas(h["hora_inicio"], h["hora_fin"]) * veces
        horas_clase += horas
        clase_por_lab[h["laboratorio_id"]] = clase_por_lab.get(h["laboratorio_id"], 0) + horas

    horas_reserva = 0.0
    reserva_por_lab: dict[int, float] = {}
    for b in _bloques(labs, desde, hasta).values("laboratorio_id", "inicio", "fin"):
        horas = max((b["fin"] - b["inicio"]).total_seconds(), 0) / 3600
        horas_reserva += horas
        reserva_por_lab[b["laboratorio_id"]] = reserva_por_lab.get(b["laboratorio_id"], 0) + horas

    dias_habiles = sum(ocurr[d] for d in DIAS)
    disponible = labs.count() * len(HORAS) * dias_habiles

    return {
        "clase": horas_clase,
        "reserva": horas_reserva,
        "total": horas_clase + horas_reserva,
        "disponible": float(disponible),
        "clase_por_lab": clase_por_lab,
        "reserva_por_lab": reserva_por_lab,
    }


def _ocupacion(uso: dict) -> float:
    if not uso["disponible"]:
        return 0.0
    return round(100 * uso["total"] / uso["disponible"], 1)


# ── Semana tipo: heatmap, curva horaria y afluencia ─────


def _semana_tipo(f: Filtros, labs, desde: date, hasta: date) -> list[list[float]]:
    """Matriz día × hora con el porcentaje de laboratorios ocupados.

    Las clases se reparten por su día de la semana; las reservas del rango se
    promedian entre las veces que ese día cayó dentro del rango, para que una
    reserva puntual no distorsione la semana tipo.
    """
    n_labs = max(labs.count(), 1)
    ocurr = _ocurrencias(desde, hasta)
    # ocupadas[dia][hora] = laboratorios ocupados (promedio por aparición del día)
    ocupadas = {d: dict.fromkeys(HORAS, 0.0) for d in DIAS}

    for h in _horarios(f, labs).values("dia_semana", "hora_inicio", "hora_fin"):
        dia = h["dia_semana"]
        if dia not in ocupadas:
            continue
        for hora in HORAS:
            if h["hora_inicio"].hour <= hora < _hora_fin_exclusiva(h["hora_fin"]):
                ocupadas[dia][hora] += 1

    for b in _bloques(labs, desde, hasta).values("inicio", "fin"):
        inicio = timezone.localtime(b["inicio"])
        fin = timezone.localtime(b["fin"])
        dia = inicio.isoweekday()
        if dia not in ocupadas:
            continue
        veces = max(ocurr.get(dia, 1), 1)
        for hora in HORAS:
            if inicio.hour <= hora < _hora_fin_exclusiva(fin):
                ocupadas[dia][hora] += 1 / veces

    return [
        [round(min(100.0, 100 * ocupadas[d][hora] / n_labs), 1) for hora in HORAS]
        for d in DIAS
    ]


def _hora_fin_exclusiva(fin) -> int:
    """Hora en la que deja de estar ocupado: 08:30 todavía ocupa la franja de 08."""
    return fin.hour + (1 if fin.minute > 0 else 0)


def _curva_horaria(matriz: list[list[float]]) -> list[float]:
    """Promedio de ocupación por hora a lo largo de la semana."""
    if not matriz:
        return [0.0] * len(HORAS)
    return [
        round(sum(fila[i] for fila in matriz) / len(matriz), 1) for i in range(len(HORAS))
    ]


def _afluencia(matriz: list[list[float]]) -> list[float]:
    """Promedio de ocupación por día de la semana."""
    return [round(sum(fila) / max(len(fila), 1), 1) for fila in matriz]


# ── Tarjetas ────────────────────────────────────────────


def _kpi_ocupacion(uso: dict, uso_prev: dict) -> KPI:
    actual = _ocupacion(uso)
    previo = _ocupacion(uso_prev)
    etiqueta, tono = _estabilidad(actual, previo)
    return KPI(
        "Tasa global de ocupación",
        f"{actual:g}",
        tono_umbral(actual, 60, 30),
        ayuda="Horas ocupadas sobre el total de horas disponibles (07:00–22:00, lunes a sábado).",
        unidad="%",
        detalle=f"{round(uso['total']):g} h de {round(uso['disponible']):g} h disponibles",
        contexto=etiqueta,
        tendencia=variacion(actual, previo),
        tendencia_etiqueta="vs. periodo anterior",
        progreso=actual,
        icono="ocupacion",
        insignia=_insignia_estable(actual, previo),
    )


def _estabilidad(actual: float, previo: float) -> tuple[str, str]:
    delta = actual - previo
    if abs(delta) < 2:
        return "Sin cambios relevantes", "info"
    if delta > 0:
        return f"Subió {abs(delta):.1f} puntos", "exito"
    return f"Bajó {abs(delta):.1f} puntos", "aviso"


def _insignia_estable(actual: float, previo: float) -> str:
    delta = abs(actual - previo)
    if delta < 2:
        return "Estable"
    return "En alza" if actual > previo else "A la baja"


def _kpi_horas(uso: dict, uso_prev: dict) -> KPI:
    return KPI(
        "Horas de laboratorio dictadas",
        f"{round(uso['total']):g}",
        "marca",
        ayuda="Horas de clase programadas más horas de reservas confirmadas en el rango.",
        unidad="hrs",
        detalle=f"{round(uso['clase']):g} h de clase · {round(uso['reserva']):g} h de reservas",
        tendencia=variacion(uso["total"], uso_prev["total"]),
        tendencia_etiqueta="vs. periodo anterior",
        icono="reloj",
    )


def _kpi_asistencia(labs, desde: date, hasta: date, prev: tuple[date, date]) -> KPI:
    def consulta(d1, d2):
        return SolicitudAsistencia.objects.filter(
            laboratorio__in=labs, creado_en__date__gte=d1, creado_en__date__lte=d2
        )

    qs = consulta(desde, hasta)
    total = qs.count()
    respuesta = ExpressionWrapper(F("atendida_en") - F("creado_en"), output_field=DurationField())
    prom = qs.aggregate(v=Avg(respuesta, filter=Q(atendida_en__isnull=False)))["v"]
    minutos = round(prom.total_seconds() / 60) if prom else 0
    abiertas = qs.filter(
        estado__in=[EstadoSolicitud.PENDIENTE, EstadoSolicitud.EN_CURSO]
    ).count()
    return KPI(
        "Solicitudes de soporte",
        str(total),
        "aviso" if abiertas else "exito",
        ayuda="Solicitudes de asistencia creadas en el rango y su tiempo medio de respuesta.",
        detalle=f"Respuesta media: {minutos} min" if minutos else "Sin respuestas registradas",
        contexto=f"{abiertas} sin cerrar" if abiertas else "Todas atendidas",
        tendencia=variacion(total, consulta(*prev).count()),
        tendencia_etiqueta="vs. periodo anterior",
        subir_es_bueno=False,
        icono="soporte",
        insignia="Al día" if not abiertas else f"{abiertas} abiertas",
    )


def _kpi_equipos(labs) -> KPI:
    elementos = ElementoLaboratorio.objects.filter(laboratorio__in=labs)
    total = elementos.count()
    operativos = elementos.filter(estado=EstadoElemento.OPERATIVO).count()
    con_falla = elementos.filter(estado=EstadoElemento.CON_FALLA).count()
    disponibilidad = round(100 * operativos / total, 1) if total else 0.0
    return KPI(
        "Salud del parque de equipos",
        f"{disponibilidad:g}",
        tono_umbral(disponibilidad, 90, 75),
        ayuda="Porcentaje de equipos en estado operativo sobre el total registrado.",
        unidad="%",
        detalle=f"{operativos} operativos de {total}",
        contexto=f"{con_falla} con falla" if con_falla else "Sin fallas abiertas",
        progreso=disponibilidad,
        icono="equipos",
        insignia="Óptimo" if disponibilidad >= 90 else ("Atención" if disponibilidad >= 75 else "Crítico"),
    )


def _kpi_puntualidad(desde: date, hasta: date, prev: tuple[date, date]) -> KPI:
    from apps.marcaciones.models import Marcacion

    def tasa(d1, d2) -> tuple[float, int, int]:
        qs = Marcacion.objects.filter(fecha__gte=d1, fecha__lte=d2)
        total = qs.count()
        if not total:
            return 0.0, 0, 0
        retrasos = qs.filter(retraso_min__gt=0).count()
        return round(100 * (total - retrasos) / total, 1), total, retrasos

    actual, total, retrasos = tasa(desde, hasta)
    previo, _, _ = tasa(*prev)
    return KPI(
        "Puntualidad de auxiliares",
        f"{actual:g}",
        tono_umbral(actual, 90, 75),
        ayuda="Marcaciones sin retraso sobre el total de marcaciones del rango.",
        unidad="%",
        detalle=f"{total - retrasos} a tiempo de {total} marcaciones",
        contexto=f"{retrasos} con retraso" if retrasos else "Sin retrasos",
        tendencia=variacion(actual, previo),
        tendencia_etiqueta="vs. periodo anterior",
        progreso=actual,
        icono="puntualidad",
    )


def _kpi_incidencias(labs, desde: date, hasta: date, prev: tuple[date, date]) -> KPI:
    def consulta(d1, d2):
        return EntradaBitacora.objects.filter(
            laboratorio__in=labs,
            tipo=TipoEntrada.INCIDENCIA,
            creado_en__date__gte=d1,
            creado_en__date__lte=d2,
        )

    total = consulta(desde, hasta).count()
    previo = consulta(*prev).count()
    mantenimientos = EntradaBitacora.objects.filter(
        laboratorio__in=labs,
        tipo=TipoEntrada.MANTENIMIENTO,
        creado_en__date__gte=desde,
        creado_en__date__lte=hasta,
    ).count()
    return KPI(
        "Incidencias registradas",
        str(total),
        "exito" if total == 0 else ("aviso" if total <= 5 else "peligro"),
        ayuda="Fallas e incidencias anotadas en la bitácora durante el rango.",
        detalle=f"{mantenimientos} mantenimientos ejecutados",
        contexto="Sin incidencias en el periodo" if not total else f"{total} en {(hasta - desde).days + 1} días",
        tendencia=variacion(total, previo),
        tendencia_etiqueta="vs. periodo anterior",
        subir_es_bueno=False,
        icono="incidencias",
    )


# ── Gráficos ────────────────────────────────────────────


def _grafico_heatmap(matriz: list[list[float]]) -> Grafico:
    return Grafico(
        HEATMAP,
        f"Mapa de calor de ocupación ({HORA_ABRE:02d}:00 a {HORA_CIERRA:02d}:00)",
        filas=[DIA_CORTO[d] for d in DIAS],
        columnas=[f"{h:02d}" for h in HORAS],
        matriz=matriz,
        ancho=2,
        subtitulo="Porcentaje de laboratorios ocupados en cada franja de la semana tipo.",
        formato=F_PORCENTAJE,
        maximo=100,
        escala="semaforo",
    )


def _grafico_curva(matriz: list[list[float]]) -> Grafico:
    curva = _curva_horaria(matriz)
    pico = max(curva) if curva else 0
    return Grafico(
        AREA,
        f"Curva de demanda horaria ({HORA_ABRE:02d}:00 a {HORA_CIERRA:02d}:00)",
        etiquetas=[f"{h:02d}:00" for h in HORAS],
        series=[serie("Ocupación media", curva, color(0))],
        ancho=2,
        subtitulo=f"Pico de demanda en {pico:g}% de los laboratorios.",
        formato=F_PORCENTAJE,
        maximo=100,
        referencia=75,
        etiqueta_referencia="Umbral de saturación (75%)",
    )


def _grafico_afluencia(matriz: list[list[float]]) -> Grafico:
    valores = _afluencia(matriz)
    return Grafico(
        BARRAS_H,
        "Afluencia semanal",
        etiquetas=[NOMBRE_DIA[d] for d in DIAS],
        series=[serie("Ocupación media", valores, color(0))],
        subtitulo="Ocupación media de cada día de la semana.",
        formato=F_PORCENTAJE,
        maximo=100,
    )


def _grafico_por_lab(labs, uso: dict) -> Grafico:
    datos = []
    for lab in labs:
        horas = uso["clase_por_lab"].get(lab.id, 0) + uso["reserva_por_lab"].get(lab.id, 0)
        if horas > 0:
            datos.append((lab.codigo or lab.nombre, round(horas, 1)))
    datos.sort(key=lambda x: -x[1])
    datos = datos[:10]
    return Grafico(
        DONA,
        "Distribución de uso por laboratorio",
        etiquetas=[n for n, _ in datos],
        series=[serie("Horas", [v for _, v in datos])],
        subtitulo="Horas de uso acumuladas en el rango seleccionado.",
        formato=F_HORAS,
    )


def _grafico_reservas(labs, desde: date, hasta: date) -> Grafico:
    """Reservas confirmadas frente a las que quedaron por aprobar, mes a mes."""
    qs = Reserva.objects.filter(
        bloques__laboratorio__in=labs,
        bloques__inicio__date__gte=desde,
        bloques__inicio__date__lte=hasta,
    ).distinct()
    estados = [
        (EstadoReserva.CONFIRMADA, "Confirmadas", color(1)),
        (EstadoReserva.PENDIENTE, "Por aprobar", color(2)),
        (EstadoReserva.CANCELADA, "Canceladas", color(3)),
    ]
    por_mes: dict[tuple[int, int], dict[str, int]] = {}
    for r in qs.values("estado", "creado_en"):
        fecha = timezone.localtime(r["creado_en"]).date()
        casilla = por_mes.setdefault(
            (fecha.year, fecha.month), {e: 0 for e, _, _ in estados}
        )
        if r["estado"] in casilla:
            casilla[r["estado"]] += 1
    claves = sorted(por_mes)
    return Grafico(
        BARRAS,
        "Reservas confirmadas y pendientes",
        etiquetas=[f"{_MESES[m - 1]} {a}" for a, m in claves],
        series=[
            serie(nombre, [por_mes[c][estado] for c in claves], col)
            for estado, nombre, col in estados
        ],
        subtitulo="Evolución mensual de la demanda de reservas.",
    )


def _grafico_soporte(labs, desde: date, hasta: date) -> Grafico:
    qs = SolicitudAsistencia.objects.filter(
        laboratorio__in=labs, creado_en__date__gte=desde, creado_en__date__lte=hasta
    )
    por_dia: dict[date, int] = {}
    for s in qs.values("creado_en"):
        fecha = timezone.localtime(s["creado_en"]).date()
        por_dia[fecha] = por_dia.get(fecha, 0) + 1
    claves = sorted(por_dia)
    return Grafico(
        LINEAS,
        "Solicitudes de soporte por día",
        etiquetas=[c.strftime("%d/%m") for c in claves],
        series=[serie("Solicitudes", [por_dia[c] for c in claves], color(3))],
        subtitulo="Carga diaria de soporte en el rango seleccionado.",
    )


# ── Tabla de detalle ────────────────────────────────────


def _tabla(labs, uso: dict, desde: date, hasta: date) -> tuple[list[Columna], list[list]]:
    ocurr = _ocurrencias(desde, hasta)
    dias_habiles = sum(ocurr[d] for d in DIAS)
    tope = len(HORAS) * dias_habiles

    incidencias = dict(
        EntradaBitacora.objects.filter(
            laboratorio__in=labs,
            tipo=TipoEntrada.INCIDENCIA,
            creado_en__date__gte=desde,
            creado_en__date__lte=hasta,
        )
        .values_list("laboratorio_id")
        .annotate(n=Count("id"))
    )
    soporte = dict(
        SolicitudAsistencia.objects.filter(
            laboratorio__in=labs, creado_en__date__gte=desde, creado_en__date__lte=hasta
        )
        .values_list("laboratorio_id")
        .annotate(n=Count("id"))
    )

    filas = []
    for lab in labs:
        clase = uso["clase_por_lab"].get(lab.id, 0)
        reserva = uso["reserva_por_lab"].get(lab.id, 0)
        ocupacion = round(100 * (clase + reserva) / tope, 1) if tope else 0
        filas.append([
            f"{lab.codigo} · {lab.nombre}",
            lab.capacidad,
            round(clase, 1),
            round(reserva, 1),
            ocupacion,
            incidencias.get(lab.id, 0),
            soporte.get(lab.id, 0),
        ])
    filas.sort(key=lambda f: -f[4])

    columnas = [
        Columna("lab", "Laboratorio", TEXTO, 2.6),
        Columna("cap", "Aforo", NUMERO, 0.8),
        Columna("clase", "Horas de clase", NUMERO, 1.1),
        Columna("res", "Horas de reserva", NUMERO, 1.1),
        Columna("ocup", "Ocupación", PORCENTAJE, 1),
        Columna("inc", "Incidencias", NUMERO, 1),
        Columna("sop", "Soporte", NUMERO, 0.9),
    ]
    return columnas, filas


# ── Entrada principal ───────────────────────────────────


def resumen(f: Filtros | None = None) -> Resultado:
    f = f or Filtros()
    desde, hasta = _rango(f)
    prev = _anterior(desde, hasta)
    labs = _laboratorios(f)

    uso = _horas_usadas(f, labs, desde, hasta)
    uso_prev = _horas_usadas(f, labs, *prev)
    matriz = _semana_tipo(f, labs, desde, hasta)

    kpis = [
        _kpi_ocupacion(uso, uso_prev),
        _kpi_horas(uso, uso_prev),
        _kpi_asistencia(labs, desde, hasta, prev),
        _kpi_equipos(labs),
        _kpi_puntualidad(desde, hasta, prev),
        _kpi_incidencias(labs, desde, hasta, prev),
    ]

    graficos = [
        _grafico_heatmap(matriz),
        _grafico_curva(matriz),
        _grafico_afluencia(matriz),
        _grafico_por_lab(labs, uso),
        _grafico_reservas(labs, desde, hasta),
        _grafico_soporte(labs, desde, hasta),
    ]

    columnas, filas = _tabla(labs, uso, desde, hasta)
    return Resultado(columnas=columnas, filas=filas, graficos=graficos, kpis=kpis)
