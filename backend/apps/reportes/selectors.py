"""Un selector por reporte: consulta la base y arma el `Resultado`
(columnas, filas, gráficos y KPI). Cada uno se registra en el catálogo.

Las consultas pesadas van agregadas en la base (`values().annotate()`); solo se
trae a Python lo justo para dar formato.
"""

from datetime import timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Max, Q
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek
from django.utils import timezone

from apps.asistencia.models import CategoriaAsistencia, EstadoSolicitud, SolicitudAsistencia
from apps.bitacora.models import EntradaBitacora, RevisionProgramada, TipoEntrada
from apps.inventario.models import Activo, EstadoActivo, ItemVerificacion, ResultadoVerificacion
from apps.laboratorios.models import (
    ElementoLaboratorio,
    EstadoElemento,
    Laboratorio,
    RevelacionCredencial,
    Software,
)
from apps.notificaciones.models import Notificacion, TipoNotificacion
from apps.objetos_perdidos.models import EstadoObjeto, ObjetoPerdido
from apps.planificacion.models import EstadoReserva, Horario, PeriodoAcademico, Reserva
from apps.respaldos.models import Respaldo
from apps.tareas.models import EstadoTarea, Prioridad, Tarea
from apps.usuarios.models import Usuario

from .base import (
    AREA,
    BARRAS_APILADAS,
    BARRAS_H,
    DONA,
    DURACION,
    FECHA,
    F_HORAS,
    F_MINUTOS,
    HEATMAP,
    KPI,
    NUMERO,
    PORCENTAJE,
    TEXTO,
    Columna,
    Grafico,
    Resultado,
    color,
    serie,
    tono_umbral,
)
from .catalogo import registrar
from .consulta import Filtros

_MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
_DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
_TRUNC = {"dia": TruncDay, "semana": TruncWeek, "mes": TruncMonth}


# ── Helpers ─────────────────────────────────────────────


def _por_choices(qs, campo: str, choices) -> list[tuple]:
    """[(valor, etiqueta, cantidad)] siguiendo el orden de las opciones del modelo."""
    cuenta = {r[campo]: r["n"] for r in qs.values(campo).annotate(n=Count("id"))}
    return [(valor, etiqueta, cuenta.get(valor, 0)) for valor, etiqueta in choices]


def _nombre(apellidos: str | None, nombres: str | None) -> str:
    return f"{apellidos or ''}, {nombres or ''}".strip(", ") or "—"


def _periodo_label(valor, agrupar: str) -> str:
    if valor is None:
        return "—"
    if agrupar == "mes":
        return f"{_MESES[valor.month - 1]} {valor.year}"
    return valor.strftime("%d/%m")


def _serie_tiempo(qs, campo: str, agrupar: str) -> tuple[list[str], list[int]]:
    trunc = _TRUNC.get(agrupar, TruncMonth)
    filas = qs.annotate(_p=trunc(campo)).values("_p").annotate(n=Count("id")).order_by("_p")
    etiquetas, datos = [], []
    for f in filas:
        if f["_p"] is None:
            continue
        etiquetas.append(_periodo_label(f["_p"], agrupar))
        datos.append(f["n"])
    return etiquetas, datos


def _minutos(delta) -> int:
    return round(delta.total_seconds() / 60) if delta else 0


def _dur(minutos: int) -> str:
    if not minutos:
        return "—"
    h, m = divmod(int(minutos), 60)
    return f"{h} h {m} min" if h else f"{m} min"


# ════════════════════════════════════════════════════════
#  USO DE LABORATORIOS
# ════════════════════════════════════════════════════════


@registrar("reservas_estado", "Reservas por estado", "uso",
           "Cuántas reservas hay por estado (por aprobar, confirmadas, canceladas).",
           ["rango"], icono="calendar")
def reservas_estado(f: Filtros) -> Resultado:
    qs = f.entre(Reserva.objects.all(), "creado_en")
    datos = _por_choices(qs, "estado", EstadoReserva.choices)
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    total = sum(valores)
    conf = dict((v, n) for v, _, n in datos)
    tasa = round(100 * conf.get("confirmada", 0) / total) if total else 0
    por_aprobar = conf.get("pendiente", 0)
    kpis = [
        KPI("Total de reservas", str(total), "info", icono="reservas",
            detalle=f"{len(etiquetas)} estados posibles"),
        KPI("Confirmadas", str(conf.get("confirmada", 0)), "exito", icono="check",
            detalle="Ocupan el laboratorio"),
        KPI("Por aprobar", str(por_aprobar), "aviso" if por_aprobar else "exito", icono="reloj",
            detalle="Esperan decisión del administrador" if por_aprobar else "Nada pendiente"),
        KPI("Tasa de confirmación", str(tasa), tono_umbral(tasa, 80, 55), unidad="%",
            icono="ocupacion", progreso=tasa, detalle=f"{conf.get('confirmada', 0)} de {total}"),
    ]
    graf = [Grafico(DONA, "Reservas por estado", etiquetas=etiquetas, series=[serie("n", valores)],
                    subtitulo="Cómo se reparten las reservas del rango entre los tres estados.")]
    columnas = [Columna("estado", "Estado", TEXTO, 2.5), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("reservas_laboratorio", "Reservas por laboratorio", "uso",
           "Qué laboratorios se reservan más.", ["rango"], icono="calendar")
def reservas_laboratorio(f: Filtros) -> Resultado:
    bloques = Reserva.objects.filter(estado=EstadoReserva.CONFIRMADA)
    bloques = f.entre(bloques, "creado_en")
    filas_bd = (
        bloques.values("bloques__laboratorio__nombre")
        .annotate(n=Count("id", distinct=True))
        .order_by("-n")
    )
    etiquetas, valores, filas = [], [], []
    for r in filas_bd:
        nombre = r["bloques__laboratorio__nombre"] or "—"
        etiquetas.append(nombre)
        valores.append(r["n"])
        filas.append([nombre, r["n"]])
    graf = [Grafico(BARRAS_H, "Reservas confirmadas por laboratorio",
                    etiquetas=etiquetas[:12], series=[serie("Reservas", valores[:12])], ancho=2,
                    subtitulo="Ranking de los laboratorios más solicitados en el rango.")]
    kpis = [KPI("Laboratorios con reservas", str(len(filas)), "info", icono="equipos",
                detalle=f"El más pedido: {etiquetas[0]}" if etiquetas else "Sin reservas en el rango"),
            KPI("Total reservas confirmadas", str(sum(valores)), "marca", icono="reservas",
                detalle=f"Promedio {round(sum(valores) / len(filas), 1)} por laboratorio" if filas else "")]
    columnas = [Columna("lab", "Laboratorio", TEXTO, 3), Columna("n", "Reservas", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("reservas_docente", "Reservas por solicitante", "uso",
           "Quién solicita más reservas.", ["rango"], icono="person")
def reservas_docente(f: Filtros) -> Resultado:
    qs = f.entre(Reserva.objects.all(), "creado_en")
    filas_bd = (
        qs.values("solicitante__apellidos", "solicitante__nombres", "solicitante_externo")
        .annotate(n=Count("id"))
        .order_by("-n")
    )
    etiquetas, valores, filas = [], [], []
    for r in filas_bd:
        if r["solicitante__apellidos"] or r["solicitante__nombres"]:
            nombre = _nombre(r["solicitante__apellidos"], r["solicitante__nombres"])
        else:
            nombre = r["solicitante_externo"] or "Externo"
        etiquetas.append(nombre)
        valores.append(r["n"])
        filas.append([nombre, r["n"]])
    graf = [Grafico(BARRAS_H, "Reservas por solicitante",
                    etiquetas=etiquetas[:12], series=[serie("Reservas", valores[:12])], ancho=2,
                    subtitulo="Quiénes concentran la demanda de reservas.")]
    kpis = [KPI("Solicitantes distintos", str(len(filas)), "info", icono="persona",
                detalle=f"El más activo: {etiquetas[0]}" if etiquetas else "Sin solicitudes"),
            KPI("Reservas solicitadas", str(sum(valores)), "marca", icono="reservas",
                detalle=f"{valores[0]} del solicitante más activo" if valores else "")]
    columnas = [Columna("sol", "Solicitante", TEXTO, 3), Columna("n", "Reservas", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("ocupacion_laboratorios", "Horas de clase por laboratorio", "uso",
           "Horas semanales de clase programadas en cada laboratorio (según los horarios vigentes).",
           ["periodo"], icono="clock")
def ocupacion_laboratorios(f: Filtros) -> Resultado:
    horarios = Horario.objects.filter(activo=True).select_related("laboratorio")
    if f.periodo:
        horarios = horarios.filter(periodo_id=f.periodo)
    horas_por_lab: dict[str, float] = {}
    for h in horarios.values("laboratorio__nombre", "hora_inicio", "hora_fin"):
        ini, fin = h["hora_inicio"], h["hora_fin"]
        dur = (fin.hour * 60 + fin.minute) - (ini.hour * 60 + ini.minute)
        if dur > 0:
            horas_por_lab[h["laboratorio__nombre"] or "—"] = horas_por_lab.get(h["laboratorio__nombre"] or "—", 0) + dur / 60
    orden = sorted(horas_por_lab.items(), key=lambda x: -x[1])
    etiquetas = [n for n, _ in orden]
    valores = [round(v, 1) for _, v in orden]
    filas = [[n, f"{v:g} h"] for n, v in zip(etiquetas, valores, strict=True)]
    graf = [Grafico(BARRAS_H, "Horas de clase semanales por laboratorio",
                    etiquetas=etiquetas[:12], series=[serie("Horas", valores[:12])], ancho=2,
                    formato=F_HORAS,
                    subtitulo="Carga semanal comprometida según los horarios vigentes.")]
    total_horas = round(sum(valores))
    kpis = [KPI("Horas de clase por semana", f"{total_horas:g}", "marca", unidad="hrs", icono="reloj",
                detalle=f"Repartidas en {len(filas)} laboratorios" if filas else "Sin horarios cargados"),
            KPI("Laboratorios con clase", str(len(filas)), "info", icono="equipos",
                detalle=f"El más cargado: {etiquetas[0]} ({valores[0]:g} h)" if etiquetas else ""),
            KPI("Promedio por laboratorio", f"{round(sum(valores) / len(filas), 1):g}" if filas else "0",
                "info", unidad="hrs", icono="ocupacion")]
    columnas = [Columna("lab", "Laboratorio", TEXTO, 3), Columna("h", "Horas/semana", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("mapa_calor_horarios", "Mapa de calor de horarios", "uso",
           "Dónde se concentran las clases por día y hora.", ["periodo"], icono="grid")
def mapa_calor_horarios(f: Filtros) -> Resultado:
    horarios = Horario.objects.filter(activo=True)
    if f.periodo:
        horarios = horarios.filter(periodo_id=f.periodo)
    horas = list(range(7, 22))
    columnas_lbl = [f"{h:02d}" for h in horas]
    matriz = [[0 for _ in horas] for _ in range(6)]  # Lun..Sáb
    for h in horarios.values("dia_semana", "hora_inicio"):
        # `dia_semana` va de 1 (lunes) a 7 (domingo); la matriz es Lun..Sáb.
        dia = h["dia_semana"]
        hora = h["hora_inicio"].hour
        if 1 <= dia <= 6 and hora in horas:
            matriz[dia - 1][horas.index(hora)] += 1
    graf = [Grafico(HEATMAP, "Clases por día y hora",
                    filas=_DIAS[:6], columnas=columnas_lbl, matriz=matriz, ancho=2,
                    subtitulo="Cuántas clases coinciden en cada franja. Las zonas oscuras son los cuellos de botella.")]
    columnas = [Columna("dia", "Día", TEXTO, 1)] + [Columna(f"h{h}", f"{h:02d}h", NUMERO, 0.6) for h in horas]
    filas = [[_DIAS[d], *[(v or "") for v in matriz[d]]] for d in range(6)]
    total = sum(sum(fila) for fila in matriz)
    # Día y franja con más clases simultáneas.
    por_dia = [sum(fila) for fila in matriz]
    por_hora = [sum(matriz[d][i] for d in range(6)) for i in range(len(horas))]
    dia_pico = _DIAS[por_dia.index(max(por_dia))] if total else "—"
    hora_pico = f"{horas[por_hora.index(max(por_hora))]:02d}:00" if total else "—"
    pico = max((max(fila) for fila in matriz), default=0)
    kpis = [
        KPI("Clases programadas", str(total), "info", icono="calendario",
            detalle=f"En {len([v for v in por_dia if v])} días de la semana"),
        KPI("Día más cargado", dia_pico, "marca", icono="calendario",
            detalle=f"{max(por_dia) if total else 0} clases ese día"),
        KPI("Franja pico", hora_pico, "aviso", icono="reloj",
            detalle=f"{max(por_hora) if total else 0} clases en esa hora"),
        KPI("Máximo simultáneo", str(pico), "peligro" if pico > 3 else "info", icono="ocupacion",
            detalle="Clases a la vez en una misma franja"),
    ]
    graf.append(Grafico(BARRAS_H, "Clases por día de la semana",
                        etiquetas=_DIAS[:6], series=[serie("Clases", por_dia)],
                        subtitulo="Reparto de la carga a lo largo de la semana."))
    graf.append(Grafico(AREA, "Clases por hora del día",
                        etiquetas=[f"{h:02d}:00" for h in horas],
                        series=[serie("Clases", por_hora)],
                        subtitulo="Curva de concentración horaria."))
    return Resultado(columnas, filas, graf, kpis)


# ════════════════════════════════════════════════════════
#  INVENTARIO Y EQUIPOS
# ════════════════════════════════════════════════════════


@registrar("elementos_estado", "Estado de los equipos", "equipos",
           "Cómo está el parque de equipos de cada laboratorio (operativo, con falla, mantenimiento, baja).",
           ["laboratorio"], icono="desktop")
def elementos_estado(f: Filtros) -> Resultado:
    qs = f.por_laboratorio(ElementoLaboratorio.objects.all())
    datos = _por_choices(qs, "estado", EstadoElemento.choices)
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    cuenta = {v: n for v, _, n in datos}
    total = sum(valores)
    graf = [Grafico(DONA, "Equipos por estado", etiquetas=etiquetas, series=[serie("n", valores)],
                    subtitulo="Estado del parque de equipos instalado en los laboratorios.")]
    # Barras apiladas por laboratorio.
    por_lab = (
        qs.values("laboratorio__nombre", "estado")
        .annotate(n=Count("id"))
    )
    labs: dict[str, dict] = {}
    for r in por_lab:
        labs.setdefault(r["laboratorio__nombre"] or "—", {})[r["estado"]] = r["n"]
    lab_nombres = sorted(labs)
    series_apil = []
    for i, (val, etq, _) in enumerate(datos):
        series_apil.append(serie(etq, [labs[ln].get(val, 0) for ln in lab_nombres], color(i)))
    graf.append(Grafico(BARRAS_APILADAS, "Equipos por laboratorio y estado",
                        etiquetas=lab_nombres[:14], series=[{**s, "datos": s["datos"][:14]} for s in series_apil], ancho=2,
                        subtitulo="Dónde se concentran los equipos que no están operativos."))
    operativos = cuenta.get("operativo", 0)
    con_falla = cuenta.get("con_falla", 0)
    disponibilidad = round(100 * operativos / total, 1) if total else 0.0
    kpis = [
        KPI("Total de equipos", str(total), "info", icono="equipos",
            detalle=f"En {len(lab_nombres)} laboratorios"),
        KPI("Disponibilidad", f"{disponibilidad:g}", tono_umbral(disponibilidad, 90, 75), unidad="%",
            icono="ocupacion", progreso=disponibilidad, detalle=f"{operativos} operativos de {total}",
            insignia="Óptimo" if disponibilidad >= 90 else ("Atención" if disponibilidad >= 75 else "Crítico")),
        KPI("Con falla", str(con_falla), "peligro" if con_falla else "exito", icono="incidencias",
            detalle="Requieren reparación" if con_falla else "Ningún equipo con falla"),
        KPI("En mantenimiento", str(cuenta.get("mantenimiento", 0)), "aviso", icono="revisiones",
            detalle="Fuera de servicio temporalmente"),
    ]
    columnas = [Columna("estado", "Estado", TEXTO, 2), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("elementos_con_falla", "Equipos con falla o en mantenimiento", "equipos",
           "Lista de los equipos que no están operativos.", ["laboratorio"], icono="warning")
def elementos_con_falla(f: Filtros) -> Resultado:
    qs = f.por_laboratorio(
        ElementoLaboratorio.objects.exclude(estado=EstadoElemento.OPERATIVO).select_related("laboratorio", "tipo")
    ).order_by("laboratorio__nombre", "etiqueta")
    etiquetas_estado = dict(EstadoElemento.choices)
    filas = [
        [
            e.laboratorio.nombre,
            e.etiqueta or "—",
            e.tipo.nombre if e.tipo else "—",
            etiquetas_estado.get(e.estado, e.estado),
            e.codigo_activo or "—",
        ]
        for e in qs
    ]
    columnas = [
        Columna("lab", "Laboratorio", TEXTO, 2),
        Columna("etq", "Etiqueta", TEXTO, 1),
        Columna("tipo", "Tipo", TEXTO, 1.4),
        Columna("estado", "Estado", TEXTO, 1.2),
        Columna("cod", "Código activo", TEXTO, 1.2),
    ]
    # Gráfico: dónde se concentran los equipos caídos.
    por_lab: dict[str, int] = {}
    por_estado: dict[str, int] = {}
    for fila in filas:
        por_lab[fila[0]] = por_lab.get(fila[0], 0) + 1
        por_estado[fila[3]] = por_estado.get(fila[3], 0) + 1
    orden_lab = sorted(por_lab.items(), key=lambda x: -x[1])[:12]
    graf = [
        Grafico(BARRAS_H, "Equipos no operativos por laboratorio",
                etiquetas=[n for n, _ in orden_lab], series=[serie("Equipos", [v for _, v in orden_lab])],
                ancho=2, subtitulo="Dónde conviene priorizar el mantenimiento."),
        Grafico(DONA, "Reparto por estado", etiquetas=list(por_estado),
                series=[serie("n", list(por_estado.values()))],
                subtitulo="Con falla, en mantenimiento o de baja."),
    ]
    kpis = [
        KPI("Equipos no operativos", str(len(filas)), "peligro" if filas else "exito",
            icono="incidencias", detalle=f"En {len(por_lab)} laboratorios" if filas else "Todo el parque operativo"),
        KPI("Laboratorio más afectado", orden_lab[0][0] if orden_lab else "—", "aviso",
            icono="equipos", detalle=f"{orden_lab[0][1]} equipos caídos" if orden_lab else ""),
    ]
    return Resultado(columnas, filas, graf, kpis)


@registrar("software_instalado", "Software instalado", "equipos",
           "En cuántos laboratorios está instalado cada programa del catálogo.", [], icono="apps")
def software_instalado(f: Filtros) -> Resultado:
    qs = Software.objects.annotate(labs=Count("laboratorios", distinct=True)).order_by("-labs", "nombre")
    etiquetas, valores, filas = [], [], []
    for s in qs:
        etiquetas.append(s.nombre)
        valores.append(s.labs)
        filas.append([s.nombre, s.version or "—", s.labs])
    graf = [Grafico(BARRAS_H, "Programas por número de laboratorios",
                    etiquetas=etiquetas[:14], series=[serie("Laboratorios", valores[:14])], ancho=2,
                    subtitulo="Qué software está más extendido en el parque.")]
    sin_instalar = len([v for v in valores if v == 0])
    kpis = [
        KPI("Programas en el catálogo", str(len(filas)), "info", icono="software",
            detalle=f"{len(filas) - sin_instalar} instalados en algún laboratorio"),
        KPI("El más extendido", etiquetas[0] if etiquetas else "—", "marca", icono="check",
            detalle=f"En {valores[0]} laboratorios" if valores else ""),
        KPI("Sin instalar", str(sin_instalar), "aviso" if sin_instalar else "exito", icono="incidencias",
            detalle="Están en el catálogo pero en ningún laboratorio" if sin_instalar else "Todo el catálogo en uso"),
    ]
    columnas = [Columna("sw", "Programa", TEXTO, 3), Columna("ver", "Versión", TEXTO, 1),
                Columna("labs", "Laboratorios", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("inventario_estado", "Activos por estado", "equipos",
           "Los activos fijos del inventario por estado.", [], icono="box")
def inventario_estado(f: Filtros) -> Resultado:
    qs = Activo.objects.all()
    datos = _por_choices(qs, "estado", EstadoActivo.choices)
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    cuenta = {v: n for v, _, n in datos}
    graf = [Grafico(DONA, "Activos por estado", etiquetas=etiquetas, series=[serie("n", valores)],
                    subtitulo="Situación de los activos fijos registrados en el inventario.")]
    total_act = sum(valores)
    operativos = cuenta.get("operativo", 0)
    averiados = cuenta.get("danado", 0) + cuenta.get("en_reparacion", 0)
    salud = round(100 * operativos / total_act, 1) if total_act else 0.0
    kpis = [
        KPI("Total de activos", str(total_act), "info", icono="inventario"),
        KPI("Operativos", f"{salud:g}", tono_umbral(salud, 90, 75), unidad="%", icono="check",
            progreso=salud, detalle=f"{operativos} de {total_act} activos"),
        KPI("Dañados o en reparación", str(averiados), "aviso" if averiados else "exito",
            icono="revisiones", detalle="Fuera de servicio" if averiados else "Ninguno averiado"),
        KPI("De baja", str(cuenta.get("baja", 0)), "neutro", icono="incidencias",
            detalle="Retirados definitivamente"),
    ]
    columnas = [Columna("estado", "Estado", TEXTO, 2), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("inventario_lugar", "Activos por lugar", "equipos",
           "Cuántos activos hay en cada lugar (laboratorio, depósito…).", [], icono="location")
def inventario_lugar(f: Filtros) -> Resultado:
    filas_bd = (
        Activo.objects.values("lugar__nombre").annotate(n=Count("id")).order_by("-n")
    )
    etiquetas, valores, filas = [], [], []
    for r in filas_bd:
        nombre = r["lugar__nombre"] or "—"
        etiquetas.append(nombre)
        valores.append(r["n"])
        filas.append([nombre, r["n"]])
    graf = [Grafico(BARRAS_H, "Activos por lugar",
                    etiquetas=etiquetas[:14], series=[serie("Activos", valores[:14])], ancho=2,
                    subtitulo="Dónde está repartido el inventario.")]
    kpis = [
        KPI("Lugares con activos", str(len(filas)), "info", icono="ubicacion"),
        KPI("Activos registrados", str(sum(valores)), "marca", icono="inventario",
            detalle=f"Promedio {round(sum(valores) / len(filas), 1)} por lugar" if filas else ""),
        KPI("Lugar con más activos", etiquetas[0] if etiquetas else "—", "info", icono="ubicacion",
            detalle=f"{valores[0]} activos" if valores else ""),
    ]
    columnas = [Columna("lugar", "Lugar", TEXTO, 3), Columna("n", "Activos", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("verificaciones_resultados", "Resultados de verificaciones", "equipos",
           "Cómo salieron los activos en las verificaciones de inventario (están, faltan, dañados…).",
           ["rango"], icono="check")
def verificaciones_resultados(f: Filtros) -> Resultado:
    qs = f.entre(ItemVerificacion.objects.all(), "verificado_en")
    datos = _por_choices(qs, "resultado", ResultadoVerificacion.choices)
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    cuenta = {v: n for v, _, n in datos}
    total = sum(valores)
    graf = [Grafico(DONA, "Ítems por resultado", etiquetas=etiquetas, series=[serie("n", valores)],
                    subtitulo="Cómo salieron los activos en las verificaciones del rango.")]
    faltantes = cuenta.get("falta", 0)
    conformes = cuenta.get("esta", 0)
    pendientes = cuenta.get("pendiente", 0)
    # La conformidad se mide sobre lo efectivamente revisado: los "sin revisar"
    # no son ni conformes ni novedades, así que quedan fuera del denominador.
    revisados = total - pendientes
    conformidad = round(100 * conformes / revisados, 1) if revisados else 0.0
    kpis = [
        KPI("Ítems verificados", str(revisados), "info", icono="verificar",
            detalle=f"{pendientes} sin revisar" if pendientes else "Verificación completa"),
        KPI("Conformidad", f"{conformidad:g}", tono_umbral(conformidad, 95, 85), unidad="%",
            icono="check", progreso=conformidad, detalle=f"{conformes} sin novedad de {revisados}"),
        KPI("Faltantes", str(faltantes), "peligro" if faltantes else "exito", icono="incidencias",
            detalle="No se encontraron en su lugar" if faltantes else "Ningún faltante"),
        KPI("En otro lugar o dañados", str(cuenta.get("otro_lugar", 0) + cuenta.get("danado", 0)),
            "aviso", icono="ubicacion", detalle="Requieren regularización"),
    ]
    columnas = [Columna("res", "Resultado", TEXTO, 2), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("auditoria_credenciales", "Auditoría de credenciales", "equipos",
           "Quién reveló las credenciales de laboratorio y cuándo.", ["rango", "laboratorio"], icono="key")
def auditoria_credenciales(f: Filtros) -> Resultado:
    qs = RevelacionCredencial.objects.select_related("usuario", "credencial", "credencial__laboratorio")
    qs = f.entre(qs, "fecha")
    if f.laboratorio:
        qs = qs.filter(credencial__laboratorio_id=f.laboratorio)
    qs = qs.order_by("-fecha")[:1000]
    filas = [
        [
            timezone.localtime(r.fecha).strftime("%d/%m/%Y %H:%M"),
            r.usuario.nombre_completo if r.usuario else "—",
            r.credencial.laboratorio.nombre if r.credencial and r.credencial.laboratorio else "—",
            r.credencial.descripcion if r.credencial else "—",
        ]
        for r in qs
    ]
    # Serie de tiempo + top usuarios.
    etiquetas, valores = _serie_tiempo(f.entre(RevelacionCredencial.objects.all(), "fecha"), "fecha", f.agrupar or "mes")
    graf = [Grafico(AREA, "Revelaciones en el tiempo", etiquetas=etiquetas,
                    series=[serie("Revelaciones", valores)], ancho=2,
                    subtitulo="Un pico sostenido merece revisarse: las credenciales son material sensible.")]
    # Quiénes consultan más credenciales.
    por_usuario: dict[str, int] = {}
    for fila in filas:
        por_usuario[fila[1]] = por_usuario.get(fila[1], 0) + 1
    orden_u = sorted(por_usuario.items(), key=lambda x: -x[1])[:12]
    if orden_u:
        graf.append(Grafico(BARRAS_H, "Quién consulta más credenciales",
                            etiquetas=[n for n, _ in orden_u],
                            series=[serie("Revelaciones", [v for _, v in orden_u])],
                            subtitulo="Ranking de usuarios por cantidad de consultas."))
    kpis = [
        KPI("Revelaciones", str(len(filas)), "info", icono="llave",
            detalle=f"De {len(por_usuario)} usuarios distintos" if por_usuario else "Sin registros en el rango"),
        KPI("Usuario más frecuente", orden_u[0][0] if orden_u else "—", "aviso", icono="persona",
            detalle=f"{orden_u[0][1]} consultas" if orden_u else ""),
    ]
    columnas = [
        Columna("fecha", "Fecha", FECHA, 1.4),
        Columna("usuario", "Quién la vio", TEXTO, 2),
        Columna("lab", "Laboratorio", TEXTO, 2),
        Columna("desc", "Credencial", TEXTO, 2),
    ]
    return Resultado(columnas, filas, graf, kpis)


# ════════════════════════════════════════════════════════
#  MANTENIMIENTO Y BITÁCORA
# ════════════════════════════════════════════════════════


@registrar("bitacora_tipo", "Bitácora por tipo", "mantenimiento",
           "Entradas de bitácora por tipo (instalación, revisión, mantenimiento, incidencia, limpieza).",
           ["rango", "laboratorio"], icono="book")
def bitacora_tipo(f: Filtros) -> Resultado:
    qs = f.por_laboratorio(f.entre(EntradaBitacora.objects.all(), "fecha"))
    datos = _por_choices(qs, "tipo", TipoEntrada.choices)
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    graf = [Grafico(BARRAS_H, "Entradas por tipo", etiquetas=etiquetas,
                    series=[serie("Entradas", valores)], ancho=2,
                    subtitulo="En qué se va el trabajo registrado en la bitácora.")]
    etq_t, val_t = _serie_tiempo(qs, "fecha", f.agrupar or "mes")
    graf.append(Grafico(AREA, "Entradas en el tiempo", etiquetas=etq_t,
                        series=[serie("Entradas", val_t)], ancho=2,
                        subtitulo="Ritmo de registro a lo largo del periodo."))
    cuenta_t = {v: n for v, _, n in datos}
    tipo_top = etiquetas[valores.index(max(valores))] if valores and max(valores) else "—"
    kpis = [
        KPI("Entradas de bitácora", str(sum(valores)), "info", icono="bitacora"),
        KPI("Tipo más frecuente", tipo_top, "marca", icono="etiqueta",
            detalle=f"{max(valores)} entradas" if valores else ""),
        KPI("Incidencias", str(cuenta_t.get("incidencia", 0)),
            "peligro" if cuenta_t.get("incidencia", 0) else "exito", icono="incidencias",
            detalle="Fallas registradas en el rango"),
        KPI("Mantenimientos", str(cuenta_t.get("mantenimiento", 0)), "exito", icono="revisiones",
            detalle="Trabajos preventivos y correctivos"),
    ]
    columnas = [Columna("tipo", "Tipo", TEXTO, 2), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("bitacora_laboratorio", "Bitácora por laboratorio", "mantenimiento",
           "Cuántas entradas de bitácora tiene cada laboratorio.", ["rango"], icono="book")
def bitacora_laboratorio(f: Filtros) -> Resultado:
    qs = f.entre(EntradaBitacora.objects.all(), "fecha")
    filas_bd = qs.values("laboratorio__nombre").annotate(n=Count("id")).order_by("-n")
    etiquetas, valores, filas = [], [], []
    for r in filas_bd:
        nombre = r["laboratorio__nombre"] or "—"
        etiquetas.append(nombre)
        valores.append(r["n"])
        filas.append([nombre, r["n"]])
    graf = [Grafico(BARRAS_H, "Entradas por laboratorio",
                    etiquetas=etiquetas[:14], series=[serie("Entradas", valores[:14])], ancho=2,
                    subtitulo="Qué laboratorios generan más trabajo registrado.")]
    kpis = [
        KPI("Total de entradas", str(sum(valores)), "info", icono="bitacora",
            detalle=f"En {len(filas)} laboratorios" if filas else "Sin entradas en el rango"),
        KPI("Laboratorio más activo", etiquetas[0] if etiquetas else "—", "marca", icono="equipos",
            detalle=f"{valores[0]} entradas" if valores else ""),
        KPI("Promedio por laboratorio", f"{round(sum(valores) / len(filas), 1):g}" if filas else "0",
            "info", icono="ocupacion"),
    ]
    columnas = [Columna("lab", "Laboratorio", TEXTO, 3), Columna("n", "Entradas", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("revisiones_cumplimiento", "Cumplimiento de revisiones", "mantenimiento",
           "Revisiones periódicas vencidas, próximas y al día.", [], icono="refresh")
def revisiones_cumplimiento(f: Filtros) -> Resultado:
    hoy = timezone.localdate()
    qs = RevisionProgramada.objects.filter(activa=True).select_related("laboratorio")
    vencidas = qs.filter(proxima_fecha__lt=hoy).count()
    proximas = qs.filter(proxima_fecha__gte=hoy, proxima_fecha__lte=hoy + timedelta(days=7)).count()
    al_dia = qs.filter(proxima_fecha__gt=hoy + timedelta(days=7)).count()
    etiquetas = ["Vencidas", "Próximas (7 días)", "Al día"]
    valores = [vencidas, proximas, al_dia]
    graf = [Grafico(DONA, "Estado de las revisiones", etiquetas=etiquetas,
                    series=[serie("n", valores, None)],
                    subtitulo="Cumplimiento del plan de revisiones periódicas.")]
    filas = [
        [
            r.laboratorio.nombre,
            r.titulo,
            r.proxima_fecha.strftime("%d/%m/%Y") if r.proxima_fecha else "—",
            "Vencida" if r.proxima_fecha and r.proxima_fecha < hoy else "Al día",
            r.ultima_fecha.strftime("%d/%m/%Y") if r.ultima_fecha else "—",
        ]
        for r in qs.order_by("proxima_fecha")
    ]
    activas = vencidas + proximas + al_dia
    cumplimiento = round(100 * (activas - vencidas) / activas, 1) if activas else 0.0
    kpis = [
        KPI("Revisiones activas", str(activas), "info", icono="revisiones",
            detalle=f"En {len({fila[0] for fila in filas})} laboratorios" if activas else "Sin plan cargado"),
        KPI("Cumplimiento", f"{cumplimiento:g}", tono_umbral(cumplimiento, 95, 80), unidad="%",
            icono="check", progreso=cumplimiento, detalle=f"{activas - vencidas} al día de {activas}",
            insignia="Al día" if not vencidas else f"{vencidas} vencidas"),
        KPI("Vencidas", str(vencidas), "peligro" if vencidas else "exito", icono="incidencias",
            detalle="Pasó la fecha prevista" if vencidas else "Ninguna atrasada"),
        KPI("Próximas (7 días)", str(proximas), "aviso" if proximas else "info", icono="reloj",
            detalle="Conviene agendarlas ya" if proximas else "Nada en la próxima semana"),
    ]
    columnas = [
        Columna("lab", "Laboratorio", TEXTO, 2),
        Columna("titulo", "Revisión", TEXTO, 2.4),
        Columna("prox", "Próxima", FECHA, 1),
        Columna("estado", "Estado", TEXTO, 1),
        Columna("ult", "Última", FECHA, 1),
    ]
    return Resultado(columnas, filas, graf, kpis)


@registrar("incidencias", "Incidencias registradas", "mantenimiento",
           "Incidencias de la bitácora por laboratorio y en el tiempo.", ["rango", "laboratorio"], icono="warning")
def incidencias(f: Filtros) -> Resultado:
    qs = f.por_laboratorio(f.entre(EntradaBitacora.objects.filter(tipo=TipoEntrada.INCIDENCIA), "fecha"))
    por_lab = qs.values("laboratorio__nombre").annotate(n=Count("id")).order_by("-n")
    etiquetas, valores, filas = [], [], []
    for r in por_lab:
        nombre = r["laboratorio__nombre"] or "—"
        etiquetas.append(nombre)
        valores.append(r["n"])
        filas.append([nombre, r["n"]])
    graf = [Grafico(BARRAS_H, "Incidencias por laboratorio",
                    etiquetas=etiquetas[:14], series=[serie("Incidencias", valores[:14])], ancho=2,
                    subtitulo="Dónde se concentran las fallas: candidatos a mantenimiento preventivo.")]
    etq_t, val_t = _serie_tiempo(qs, "fecha", f.agrupar or "mes")
    graf.append(Grafico(AREA, "Incidencias en el tiempo", etiquetas=etq_t,
                        series=[serie("Incidencias", val_t, "#E3001B")], ancho=2,
                        subtitulo="Si la curva sube sostenidamente, el parque se está degradando."))
    total_inc = sum(valores)
    kpis = [
        KPI("Total de incidencias", str(total_inc), "peligro" if total_inc else "exito",
            icono="incidencias", detalle=f"En {len(filas)} laboratorios" if filas else "Sin fallas en el rango"),
        KPI("Laboratorio más afectado", etiquetas[0] if etiquetas else "—", "aviso", icono="equipos",
            detalle=f"{valores[0]} incidencias" if valores else ""),
        KPI("Concentración", f"{round(100 * valores[0] / total_inc)}" if total_inc else "0", "aviso",
            unidad="%", icono="ocupacion",
            progreso=round(100 * valores[0] / total_inc) if total_inc else 0,
            detalle="Del total, en el laboratorio más afectado"),
    ]
    columnas = [Columna("lab", "Laboratorio", TEXTO, 3), Columna("n", "Incidencias", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


# ════════════════════════════════════════════════════════
#  SOLICITUDES DE ASISTENCIA
# ════════════════════════════════════════════════════════


@registrar("asistencia_estado", "Asistencias por estado", "asistencia",
           "Solicitudes de apoyo por estado y en el tiempo.", ["rango"], icono="hand")
def asistencia_estado(f: Filtros) -> Resultado:
    qs = f.entre(SolicitudAsistencia.objects.all(), "creado_en")
    datos = _por_choices(qs, "estado", EstadoSolicitud.choices)
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    cuenta = {v: n for v, _, n in datos}
    graf = [Grafico(DONA, "Solicitudes por estado", etiquetas=etiquetas, series=[serie("n", valores)],
                    subtitulo="Cómo cerró el ciclo de atención en el rango.")]
    etq_t, val_t = _serie_tiempo(qs, "creado_en", f.agrupar or "mes")
    graf.append(Grafico(AREA, "Solicitudes en el tiempo", etiquetas=etq_t,
                        series=[serie("Solicitudes", val_t)], ancho=2,
                        subtitulo="Carga de soporte a lo largo del periodo."))
    total_sol = sum(valores)
    resueltas = cuenta.get("resuelta", 0)
    abiertas = cuenta.get("pendiente", 0) + cuenta.get("en_curso", 0)
    tasa_res = round(100 * resueltas / total_sol, 1) if total_sol else 0.0
    kpis = [
        KPI("Total de solicitudes", str(total_sol), "info", icono="soporte"),
        KPI("Tasa de resolución", f"{tasa_res:g}", tono_umbral(tasa_res, 85, 65), unidad="%",
            icono="check", progreso=tasa_res, detalle=f"{resueltas} resueltas de {total_sol}"),
        KPI("Abiertas", str(abiertas), "aviso" if abiertas else "exito", icono="reloj",
            detalle="Pendientes o en camino" if abiertas else "Todas cerradas",
            insignia="Atención" if abiertas else "Al día"),
        KPI("Canceladas", str(cuenta.get("cancelada", 0)), "neutro", icono="incidencias",
            detalle="Se cerraron sin atender"),
    ]
    columnas = [Columna("estado", "Estado", TEXTO, 2), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("asistencia_categoria", "Asistencias por categoría", "asistencia",
           "De qué tratan las solicitudes de apoyo (equipo, proyector, red, software…).", ["rango"], icono="tag")
def asistencia_categoria(f: Filtros) -> Resultado:
    qs = f.entre(SolicitudAsistencia.objects.all(), "creado_en")
    datos = _por_choices(qs, "categoria", CategoriaAsistencia.choices)
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    graf = [Grafico(BARRAS_H, "Solicitudes por categoría", etiquetas=etiquetas,
                    series=[serie("Solicitudes", valores)], ancho=2,
                    subtitulo="Qué falla más seguido: orienta dónde invertir en prevención.")]
    total_cat = sum(valores)
    top = etiquetas[valores.index(max(valores))] if valores and max(valores) else "—"
    kpis = [
        KPI("Total de solicitudes", str(total_cat), "info", icono="soporte"),
        KPI("Categoría más frecuente", top, "aviso", icono="etiqueta",
            detalle=f"{max(valores)} solicitudes" if valores else ""),
        KPI("Peso de la principal", f"{round(100 * max(valores) / total_cat)}" if total_cat else "0",
            "marca", unidad="%", icono="ocupacion",
            progreso=round(100 * max(valores) / total_cat) if total_cat else 0,
            detalle="Del total de solicitudes del rango"),
    ]
    columnas = [Columna("cat", "Categoría", TEXTO, 2), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("asistencia_auxiliar", "Asistencias atendidas por auxiliar", "asistencia",
           "Quién atiende más solicitudes.", ["rango"], icono="person")
def asistencia_auxiliar(f: Filtros) -> Resultado:
    qs = f.entre(SolicitudAsistencia.objects.filter(atendida_por__isnull=False), "creado_en")
    filas_bd = (
        qs.values("atendida_por__apellidos", "atendida_por__nombres")
        .annotate(n=Count("id"))
        .order_by("-n")
    )
    etiquetas, valores, filas = [], [], []
    for r in filas_bd:
        nombre = _nombre(r["atendida_por__apellidos"], r["atendida_por__nombres"])
        etiquetas.append(nombre)
        valores.append(r["n"])
        filas.append([nombre, r["n"]])
    graf = [Grafico(BARRAS_H, "Solicitudes atendidas por auxiliar",
                    etiquetas=etiquetas[:12], series=[serie("Atendidas", valores[:12])], ancho=2,
                    subtitulo="Reparto de la carga de soporte entre el equipo.")]
    kpis = [
        KPI("Auxiliares que atendieron", str(len(filas)), "info", icono="persona"),
        KPI("Solicitudes atendidas", str(sum(valores)), "marca", icono="soporte",
            detalle=f"Promedio {round(sum(valores) / len(filas), 1)} por auxiliar" if filas else ""),
        KPI("Más solicitudes atendidas", etiquetas[0] if etiquetas else "—", "exito", icono="check",
            detalle=f"{valores[0]} atendidas" if valores else ""),
    ]
    columnas = [Columna("aux", "Auxiliar", TEXTO, 3), Columna("n", "Atendidas", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("asistencia_tiempos", "Tiempos de respuesta de asistencia", "asistencia",
           "Cuánto se tarda en atender (tomar) y en resolver las solicitudes.", ["rango"], icono="clock")
def asistencia_tiempos(f: Filtros) -> Resultado:
    qs = f.entre(SolicitudAsistencia.objects.all(), "creado_en")
    respuesta = ExpressionWrapper(F("atendida_en") - F("creado_en"), output_field=DurationField())
    resolucion = ExpressionWrapper(F("cerrada_en") - F("atendida_en"), output_field=DurationField())
    ag = qs.aggregate(
        resp=Avg(respuesta, filter=Q(atendida_en__isnull=False)),
        resp_max=Max(respuesta, filter=Q(atendida_en__isnull=False)),
        resol=Avg(resolucion, filter=Q(cerrada_en__isnull=False, atendida_en__isnull=False)),
    )
    resp_min = _minutos(ag["resp"])
    resol_min = _minutos(ag["resol"])
    kpis = [
        KPI("Respuesta promedio", _dur(resp_min), tono_umbral(resp_min, 15, 30, invertido=True),
            icono="reloj", detalle="Desde que se crea hasta que alguien la toma",
            insignia="Rápido" if resp_min and resp_min <= 15 else ("Lento" if resp_min > 30 else "Normal")),
        KPI("Resolución promedio", _dur(resol_min), "info", icono="check",
            detalle="Desde que se toma hasta que se cierra"),
        KPI("Respuesta máxima", _dur(_minutos(ag["resp_max"])), "aviso", icono="incidencias",
            detalle="El peor caso del rango"),
    ]
    # Tabla por laboratorio.
    filas = []
    por_lab = (
        qs.values("laboratorio__nombre")
        .annotate(n=Count("id"), resp=Avg(respuesta, filter=Q(atendida_en__isnull=False)),
                  resol=Avg(resolucion, filter=Q(cerrada_en__isnull=False)))
        .order_by("-n")
    )
    etiquetas, valores = [], []
    for r in por_lab:
        nombre = r["laboratorio__nombre"] or "—"
        filas.append([nombre, r["n"], _dur(_minutos(r["resp"])), _dur(_minutos(r["resol"]))])
        etiquetas.append(nombre)
        valores.append(_minutos(r["resp"]))
    graf = [Grafico(BARRAS_H, "Respuesta promedio por laboratorio",
                    etiquetas=etiquetas[:12], series=[serie("Minutos", valores[:12])], ancho=2,
                    formato=F_MINUTOS,
                    subtitulo="Dónde tarda más en llegar el apoyo.")]
    columnas = [
        Columna("lab", "Laboratorio", TEXTO, 2),
        Columna("n", "Solicitudes", NUMERO, 1),
        Columna("resp", "Respuesta prom.", DURACION, 1.2),
        Columna("resol", "Resolución prom.", DURACION, 1.2),
    ]
    return Resultado(columnas, filas, graf, kpis)


# ════════════════════════════════════════════════════════
#  PUNTUALIDAD DE AUXILIARES (MARCACIONES)
# ════════════════════════════════════════════════════════


@registrar("marcaciones_puntualidad", "Puntualidad de auxiliares", "marcaciones",
           "Retrasos por auxiliar: cantidad, promedio y máximo.", ["rango"], icono="clock")
def marcaciones_puntualidad(f: Filtros) -> Resultado:
    from apps.marcaciones.models import Marcacion

    qs = f.entre(Marcacion.objects.all(), "fecha")
    filas_bd = (
        qs.values("usuario__apellidos", "usuario__nombres")
        .annotate(
            total=Count("id"),
            retrasos=Count("id", filter=Q(retraso_min__gt=0)),
            prom=Avg("retraso_min", filter=Q(retraso_min__gt=0)),
            maximo=Max("retraso_min"),
        )
        .order_by("-retrasos")
    )
    etiquetas, valores, filas = [], [], []
    tot_marc = tot_retraso = 0
    for r in filas_bd:
        nombre = _nombre(r["usuario__apellidos"], r["usuario__nombres"])
        etiquetas.append(nombre)
        valores.append(r["retrasos"])
        tot_marc += r["total"]
        tot_retraso += r["retrasos"]
        filas.append([
            nombre, r["total"], r["retrasos"],
            f"{round(r['prom'] or 0)} min", f"{r['maximo'] or 0} min",
        ])
    graf = [Grafico(BARRAS_H, "Retrasos por auxiliar",
                    etiquetas=etiquetas[:12], series=[serie("Retrasos", valores[:12])], ancho=2,
                    subtitulo="Cantidad de marcaciones fuera de hora por cada auxiliar.")]
    tasa = round(100 * tot_retraso / tot_marc) if tot_marc else 0
    puntualidad = 100 - tasa
    kpis = [
        KPI("Marcaciones", str(tot_marc), "info", icono="puntualidad",
            detalle=f"De {len(filas)} auxiliares" if filas else "Sin marcaciones en el rango"),
        KPI("Puntualidad", str(puntualidad), tono_umbral(puntualidad, 90, 75), unidad="%",
            icono="check", progreso=puntualidad, detalle=f"{tot_marc - tot_retraso} a tiempo de {tot_marc}",
            insignia="Buena" if puntualidad >= 90 else ("Regular" if puntualidad >= 75 else "Baja")),
        KPI("Con retraso", str(tot_retraso), "aviso" if tot_retraso else "exito", icono="reloj",
            detalle="Marcaron después de su hora" if tot_retraso else "Nadie llegó tarde"),
        KPI("Más retrasos", etiquetas[0] if etiquetas and valores and valores[0] else "—",
            "peligro" if valores and valores[0] else "exito", icono="incidencias",
            detalle=f"{valores[0]} retrasos" if valores and valores[0] else "Sin casos"),
    ]
    columnas = [
        Columna("aux", "Auxiliar", TEXTO, 2.4),
        Columna("tot", "Marcaciones", NUMERO, 1),
        Columna("ret", "Con retraso", NUMERO, 1),
        Columna("prom", "Retraso prom.", DURACION, 1),
        Columna("max", "Retraso máx.", DURACION, 1),
    ]
    return Resultado(columnas, filas, graf, kpis)


# ════════════════════════════════════════════════════════
#  TAREAS
# ════════════════════════════════════════════════════════


@registrar("tareas_estado", "Tareas por estado", "tareas",
           "Distribución del pizarrón de tareas por estado y prioridad.", ["laboratorio"], icono="kanban")
def tareas_estado(f: Filtros) -> Resultado:
    qs = f.por_laboratorio(Tarea.objects.all())
    datos = _por_choices(qs, "estado", EstadoTarea.choices)
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    cuenta = {v: n for v, _, n in datos}
    graf = [Grafico(DONA, "Tareas por estado", etiquetas=etiquetas, series=[serie("n", valores)],
                    subtitulo="Situación del pizarrón de tareas.")]
    prio = _por_choices(qs, "prioridad", Prioridad.choices)
    graf.append(Grafico(BARRAS_H, "Tareas por prioridad", etiquetas=[e for _, e, _ in prio],
                        series=[serie("Tareas", [n for _, _, n in prio])],
                        subtitulo="Cuánto de la carga es realmente urgente."))
    hoy = timezone.localdate()
    vencidas = qs.exclude(estado=EstadoTarea.HECHA).filter(fecha_limite__lt=hoy).count()
    total_t = sum(valores)
    hechas = cuenta.get("hecha", 0)
    avance = round(100 * hechas / total_t, 1) if total_t else 0.0
    kpis = [
        KPI("Total de tareas", str(total_t), "info", icono="tareas"),
        KPI("Avance", f"{avance:g}", tono_umbral(avance, 70, 40), unidad="%", icono="check",
            progreso=avance, detalle=f"{hechas} hechas de {total_t}"),
        KPI("Sin terminar", str(cuenta.get("pendiente", 0) + cuenta.get("en_progreso", 0)),
            "aviso", icono="reloj", detalle="Pendientes o en progreso"),
        KPI("Vencidas", str(vencidas), "peligro" if vencidas else "exito", icono="incidencias",
            detalle="Pasó la fecha límite" if vencidas else "Ninguna atrasada",
            insignia="Atención" if vencidas else "Al día"),
    ]
    columnas = [Columna("estado", "Estado", TEXTO, 2), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("tareas_responsable", "Tareas por responsable", "tareas",
           "Carga de tareas de cada responsable.", ["laboratorio"], icono="person")
def tareas_responsable(f: Filtros) -> Resultado:
    qs = f.por_laboratorio(Tarea.objects.all())
    filas_bd = (
        qs.values("responsables__apellidos", "responsables__nombres")
        .annotate(
            total=Count("id"),
            pendientes=Count("id", filter=~Q(estado=EstadoTarea.HECHA)),
        )
        .order_by("-total")
    )
    etiquetas, valores, filas = [], [], []
    for r in filas_bd:
        if not (r["responsables__apellidos"] or r["responsables__nombres"]):
            continue
        nombre = _nombre(r["responsables__apellidos"], r["responsables__nombres"])
        etiquetas.append(nombre)
        valores.append(r["total"])
        filas.append([nombre, r["total"], r["pendientes"]])
    pendientes_tot = sum(fila[2] for fila in filas)
    graf = [Grafico(BARRAS_H, "Tareas por responsable",
                    etiquetas=etiquetas[:12], series=[serie("Tareas", valores[:12])], ancho=2,
                    subtitulo="Reparto de la carga de trabajo entre el equipo.")]
    if filas:
        graf.append(Grafico(BARRAS_H, "Tareas sin terminar por responsable",
                            etiquetas=[fila[0] for fila in filas[:12]],
                            series=[serie("Sin terminar", [fila[2] for fila in filas[:12]], "#F89000")],
                            ancho=2, subtitulo="Lo que queda abierto en el pizarrón de cada uno."))
    kpis = [
        KPI("Responsables", str(len(filas)), "info", icono="persona"),
        KPI("Tareas asignadas", str(sum(valores)), "marca", icono="tareas",
            detalle=f"Promedio {round(sum(valores) / len(filas), 1)} por persona" if filas else ""),
        KPI("Sin terminar", str(pendientes_tot), "aviso" if pendientes_tot else "exito", icono="reloj",
            detalle="Suma de lo abierto en todo el equipo"),
        KPI("Mayor carga", etiquetas[0] if etiquetas else "—", "info", icono="ocupacion",
            detalle=f"{valores[0]} tareas" if valores else ""),
    ]
    columnas = [Columna("resp", "Responsable", TEXTO, 3), Columna("tot", "Total", NUMERO, 1),
                Columna("pend", "Sin terminar", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("tareas_vencidas", "Tareas vencidas", "tareas",
           "Tareas sin terminar cuya fecha límite ya pasó.", ["laboratorio"], icono="warning")
def tareas_vencidas(f: Filtros) -> Resultado:
    hoy = timezone.localdate()
    qs = f.por_laboratorio(
        Tarea.objects.exclude(estado=EstadoTarea.HECHA).filter(fecha_limite__lt=hoy)
    ).select_related("laboratorio").order_by("fecha_limite")
    etiquetas_estado = dict(EstadoTarea.choices)
    filas = [
        [
            t.titulo,
            t.laboratorio.nombre if t.laboratorio else "—",
            etiquetas_estado.get(t.estado, t.estado),
            f"{t.progreso}%",
            t.fecha_limite.strftime("%d/%m/%Y") if t.fecha_limite else "—",
            (hoy - t.fecha_limite).days if t.fecha_limite else 0,
        ]
        for t in qs
    ]
    # Gráficos: dónde y hace cuánto.
    por_lab: dict[str, int] = {}
    for fila in filas:
        por_lab[fila[1]] = por_lab.get(fila[1], 0) + 1
    orden_lab = sorted(por_lab.items(), key=lambda x: -x[1])[:12]
    atrasos = [fila[5] for fila in filas]
    tramos = ["1 a 7 días", "8 a 30 días", "Más de 30 días"]
    conteo_tramos = [0, 0, 0]
    for d in atrasos:
        conteo_tramos[0 if d <= 7 else (1 if d <= 30 else 2)] += 1
    graf = []
    if orden_lab:
        graf.append(Grafico(BARRAS_H, "Tareas vencidas por laboratorio",
                            etiquetas=[n for n, _ in orden_lab],
                            series=[serie("Vencidas", [v for _, v in orden_lab], "#E3001B")],
                            ancho=2, subtitulo="Dónde se acumula el atraso."))
        graf.append(Grafico(DONA, "Antigüedad del atraso",
                            etiquetas=tramos, series=[serie("n", conteo_tramos)],
                            subtitulo="Cuánto tiempo llevan vencidas."))
    promedio = round(sum(atrasos) / len(atrasos)) if atrasos else 0
    kpis = [
        KPI("Tareas vencidas", str(len(filas)), "peligro" if filas else "exito", icono="incidencias",
            detalle=f"En {len(por_lab)} laboratorios" if filas else "Ninguna tarea atrasada"),
        KPI("Atraso promedio", str(promedio), "aviso" if promedio else "exito", unidad="días",
            icono="reloj", detalle=f"El peor lleva {max(atrasos)} días" if atrasos else ""),
        KPI("Más de 30 días", str(conteo_tramos[2]),
            "peligro" if conteo_tramos[2] else "exito", icono="historial",
            detalle="Atrasos que ya son crónicos" if conteo_tramos[2] else "Sin atrasos crónicos"),
    ]
    columnas = [
        Columna("titulo", "Tarea", TEXTO, 2.6),
        Columna("lab", "Laboratorio", TEXTO, 1.6),
        Columna("estado", "Estado", TEXTO, 1.2),
        Columna("prog", "Avance", PORCENTAJE, 0.8),
        Columna("limite", "Fecha límite", FECHA, 1),
        Columna("dias", "Días de atraso", NUMERO, 1),
    ]
    return Resultado(columnas, filas, graf, kpis)


# ════════════════════════════════════════════════════════
#  OBJETOS PERDIDOS
# ════════════════════════════════════════════════════════


@registrar("objetos_estado", "Objetos perdidos por estado", "objetos",
           "En custodia, entregados y anulados, con la tasa de entrega.", ["rango"], icono="search")
def objetos_estado(f: Filtros) -> Resultado:
    qs = f.entre(ObjetoPerdido.objects.all(), "fecha_hallazgo")
    datos = _por_choices(qs, "estado", EstadoObjeto.choices)
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    cuenta = {v: n for v, _, n in datos}
    total = sum(valores)
    entregados = cuenta.get("entregado", 0)
    tasa = round(100 * entregados / total) if total else 0
    graf = [Grafico(DONA, "Objetos por estado", etiquetas=etiquetas, series=[serie("n", valores)],
                    subtitulo="Qué pasó con los objetos encontrados en el rango.")]
    en_custodia = cuenta.get("en_custodia", 0)
    kpis = [
        KPI("Objetos registrados", str(total), "info", icono="objetos"),
        KPI("Tasa de entrega", str(tasa), tono_umbral(tasa, 70, 40), unidad="%", icono="check",
            progreso=tasa, detalle=f"{entregados} devueltos a su dueño de {total}"),
        KPI("En custodia", str(en_custodia), "aviso" if en_custodia else "exito", icono="buscar",
            detalle="Esperando que los reclamen" if en_custodia else "Nada en custodia"),
        KPI("Anulados", str(cuenta.get("anulado", 0)), "neutro", icono="incidencias",
            detalle="Descartados del registro"),
    ]
    columnas = [Columna("estado", "Estado", TEXTO, 2), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("objetos_tiempo", "Objetos perdidos en el tiempo", "objetos",
           "Cuántos objetos se registran por periodo.", ["rango", "agrupar"], icono="search")
def objetos_tiempo(f: Filtros) -> Resultado:
    qs = f.entre(ObjetoPerdido.objects.all(), "fecha_hallazgo")
    etiquetas, valores = _serie_tiempo(qs, "fecha_hallazgo", f.agrupar or "mes")
    graf = [Grafico(AREA, "Objetos registrados", etiquetas=etiquetas,
                    series=[serie("Registrados", valores)], ancho=2,
                    subtitulo="Ritmo de hallazgos a lo largo del periodo.")]
    total_obj = sum(valores)
    pico = max(valores) if valores else 0
    kpis = [
        KPI("Total registrados", str(total_obj), "info", icono="objetos",
            detalle=f"En {len(valores)} periodos" if valores else "Sin registros en el rango"),
        KPI("Periodo con más hallazgos", etiquetas[valores.index(pico)] if pico else "—",
            "marca", icono="calendario", detalle=f"{pico} objetos" if pico else ""),
        KPI("Promedio por periodo", f"{round(total_obj / len(valores), 1):g}" if valores else "0",
            "info", icono="ocupacion"),
    ]
    columnas = [Columna("periodo", "Periodo", TEXTO, 2), Columna("n", "Registrados", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


# ════════════════════════════════════════════════════════
#  USUARIOS Y SISTEMA
# ════════════════════════════════════════════════════════


@registrar("usuarios_rol", "Usuarios por rol", "sistema",
           "Cuántos usuarios hay por rol y cuántos están activos.", [], icono="people")
def usuarios_rol(f: Filtros) -> Resultado:
    from apps.core.roles import Rol

    filas_bd = (
        Usuario.objects.values("rol")
        .annotate(total=Count("id"), activos=Count("id", filter=Q(is_active=True)))
    )
    por_rol = {r["rol"]: r for r in filas_bd}
    etiquetas, valores, filas = [], [], []
    for valor, etiqueta in Rol.choices:
        r = por_rol.get(valor, {"total": 0, "activos": 0})
        etiquetas.append(etiqueta)
        valores.append(r["total"])
        filas.append([etiqueta, r["total"], r["activos"], r["total"] - r["activos"]])
    total = sum(valores)
    activos = sum(r["activos"] for r in por_rol.values())
    graf = [Grafico(BARRAS_H, "Usuarios por rol", etiquetas=etiquetas,
                    series=[serie("Usuarios", valores)], ancho=2,
                    subtitulo="Cómo se reparte el padrón de usuarios del sistema.")]
    graf.append(Grafico(BARRAS_APILADAS, "Activos e inactivos por rol", etiquetas=etiquetas,
                        series=[
                            serie("Activos", [fila[2] for fila in filas], "#22A34A"),
                            serie("Inactivos", [fila[3] for fila in filas], "#7F8C8D"),
                        ], ancho=2,
                        subtitulo="Cuentas habilitadas frente a cuentas dadas de baja."))
    tasa_act = round(100 * activos / total, 1) if total else 0.0
    kpis = [
        KPI("Usuarios", str(total), "info", icono="personas",
            detalle=f"En {len([v for v in valores if v])} roles distintos"),
        KPI("Cuentas activas", f"{tasa_act:g}", tono_umbral(tasa_act, 85, 60), unidad="%",
            icono="check", progreso=tasa_act, detalle=f"{activos} de {total} cuentas"),
        KPI("Inactivos", str(total - activos), "neutro", icono="incidencias",
            detalle="Cuentas deshabilitadas"),
        KPI("Rol más numeroso", etiquetas[valores.index(max(valores))] if total else "—",
            "marca", icono="personas", detalle=f"{max(valores)} usuarios" if total else ""),
    ]
    columnas = [Columna("rol", "Rol", TEXTO, 2), Columna("tot", "Total", NUMERO, 1),
                Columna("act", "Activos", NUMERO, 1), Columna("inact", "Inactivos", NUMERO, 1)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("notificaciones_tipo", "Notificaciones por tipo", "sistema",
           "Volumen de notificaciones enviadas por tipo y en el tiempo.", ["rango", "agrupar"], icono="bell")
def notificaciones_tipo(f: Filtros) -> Resultado:
    qs = f.entre(Notificacion.objects.all(), "creado_en")
    datos = _por_choices(qs, "tipo", TipoNotificacion.choices)
    datos = [d for d in datos if d[2] > 0]
    etiquetas = [e for _, e, _ in datos]
    valores = [n for _, _, n in datos]
    graf = [Grafico(BARRAS_H, "Notificaciones por tipo", etiquetas=etiquetas,
                    series=[serie("Notificaciones", valores)], ancho=2,
                    subtitulo="Qué genera más avisos en el sistema.")]
    etq_t, val_t = _serie_tiempo(qs, "creado_en", f.agrupar or "mes")
    graf.append(Grafico(AREA, "Notificaciones en el tiempo", etiquetas=etq_t,
                        series=[serie("Enviadas", val_t)], ancho=2,
                        subtitulo="Volumen de envíos a lo largo del periodo."))
    total_not = sum(valores)
    kpis = [
        KPI("Notificaciones", str(total_not), "info", icono="notificaciones",
            detalle=f"De {len(etiquetas)} tipos distintos" if etiquetas else "Sin envíos en el rango"),
        KPI("Tipo más frecuente", etiquetas[valores.index(max(valores))] if valores else "—",
            "marca", icono="etiqueta", detalle=f"{max(valores)} envíos" if valores else ""),
        KPI("Promedio por periodo", f"{round(total_not / len(val_t), 1):g}" if val_t else "0",
            "info", icono="ocupacion", detalle="Según la agrupación elegida"),
    ]
    columnas = [Columna("tipo", "Tipo", TEXTO, 2), Columna("n", "Cantidad", NUMERO, 1)]
    filas = [[e, n] for e, n in zip(etiquetas, valores, strict=True)]
    return Resultado(columnas, filas, graf, kpis)


@registrar("respaldos_historial", "Historial de respaldos", "sistema",
           "Respaldos de la base de datos, con su tamaño y origen.", ["rango"], icono="database")
def respaldos_historial(f: Filtros) -> Resultado:
    qs = f.entre(Respaldo.objects.all(), "creado_en").order_by("-creado_en")[:500]
    filas = []
    total_bytes = 0
    for r in qs:
        total_bytes += r.tamano_bytes or 0
        filas.append([
            timezone.localtime(r.creado_en).strftime("%d/%m/%Y %H:%M"),
            r.archivo,
            _tamano(r.tamano_bytes),
            dict(Respaldo._meta.get_field("origen").choices or []).get(r.origen, r.origen),
        ])
    # Gráficos: ritmo de respaldos y de dónde salieron.
    por_dia: dict[str, int] = {}
    por_origen: dict[str, int] = {}
    for fila in filas:
        dia = fila[0][:10]
        por_dia[dia] = por_dia.get(dia, 0) + 1
        por_origen[fila[3]] = por_origen.get(fila[3], 0) + 1
    dias_orden = sorted(por_dia)[-30:]
    graf = []
    if dias_orden:
        graf.append(Grafico(AREA, "Respaldos por día", etiquetas=dias_orden,
                            series=[serie("Respaldos", [por_dia[d] for d in dias_orden])], ancho=2,
                            subtitulo="Un hueco en la curva es un día sin respaldo."))
        graf.append(Grafico(DONA, "Respaldos por origen", etiquetas=list(por_origen),
                            series=[serie("n", list(por_origen.values()))],
                            subtitulo="Automáticos frente a los lanzados a mano."))
    promedio_bytes = round(total_bytes / len(filas)) if filas else 0
    kpis = [
        KPI("Respaldos", str(len(filas)), "info" if filas else "peligro", icono="respaldos",
            detalle=f"El último: {filas[0][0]}" if filas else "Sin respaldos en el rango"),
        KPI("Espacio total", _tamano(total_bytes), "marca", icono="inventario",
            detalle=f"Promedio {_tamano(promedio_bytes)} por respaldo" if filas else ""),
        KPI("Días con respaldo", str(len(por_dia)), "exito" if por_dia else "peligro",
            icono="calendario", detalle="Días distintos cubiertos en el rango"),
    ]
    columnas = [
        Columna("fecha", "Fecha", FECHA, 1.4),
        Columna("archivo", "Archivo", TEXTO, 2.4),
        Columna("tam", "Tamaño", TEXTO, 1),
        Columna("origen", "Origen", TEXTO, 1),
    ]
    return Resultado(columnas, filas, graf, kpis)


def _tamano(n: int | None) -> str:
    n = n or 0
    for unidad in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}"
        n /= 1024
    return f"{n:.1f} TB"


def periodos_disponibles() -> list[dict]:
    """Para el filtro de periodo en la web."""
    return [
        {"id": p.id, "nombre": p.nombre, "vigente": p.vigente}
        for p in PeriodoAcademico.objects.order_by("-fecha_inicio")
    ]


def laboratorios_disponibles() -> list[dict]:
    return [
        {"id": lab.id, "nombre": lab.nombre}
        for lab in Laboratorio.objects.filter(activo=True).order_by("nombre")
    ]
