"""Asistente virtual para auxiliares (RF15).

Conversa en lenguaje natural usando un modelo de lenguaje gratuito al que se le
inyecta contexto real del sistema (laboratorios, solicitudes de soporte abiertas
y tareas del auxiliar) para que oriente sobre procedimientos y la atención de
solicitudes, y ayude a redactar incidencias.

Soporta dos proveedores gratuitos, elegibles con ASISTENTE_PROVEEDOR:
  - "groq"   → Groq (rápido; API key gratis en https://console.groq.com/keys, empieza con gsk_)
  - "gemini" → Google Gemini (API key gratis en https://aistudio.google.com/apikey)

No requiere paquetes extra: la llamada HTTP se hace con la librería estándar.
Si falta la API key, degrada con un mensaje claro y nunca rompe el sistema.
"""

from __future__ import annotations

import time

import requests
from django.conf import settings
from django.utils import timezone

# Modelo por defecto de cada proveedor (si ASISTENTE_MODELO queda vacío).
MODELOS_POR_DEFECTO = {
    "groq": "openai/gpt-oss-120b",
    "gemini": "gemini-3.8-flash",
}

# Groq está detrás de Cloudflare, que bloquea el User-Agent por defecto de Python
# (error 1010). Mandamos uno normal para que la petición pase.
_USER_AGENT = "Mozilla/5.0 (compatible; labficct-asistente/1.0)"


def _proveedor() -> str:
    return (settings.ASISTENTE_PROVEEDOR or "groq").lower()


def _api_key() -> str:
    return settings.GROQ_API_KEY if _proveedor() == "groq" else settings.GEMINI_API_KEY


def _modelo() -> str:
    return settings.ASISTENTE_MODELO or MODELOS_POR_DEFECTO.get(_proveedor(), "")


def asistente_disponible() -> bool:
    """True si el asistente está habilitado y hay una API key para el proveedor."""
    return bool(settings.ASISTENTE_HABILITADO and _api_key())


# ── Contexto real del sistema ────────────────────────────────────────────────

def construir_contexto(usuario) -> str:
    """Arma un resumen compacto del estado del sistema para el modelo."""
    from apps.asistencia.models import ABIERTAS, SolicitudAsistencia
    from apps.laboratorios.models import Laboratorio
    from apps.tareas.models import EstadoTarea, Tarea

    partes: list[str] = []
    partes.append(f"Fecha y hora actual: {timezone.localtime():%Y-%m-%d %H:%M}.")

    labs = list(Laboratorio.objects.filter(activo=True).order_by("codigo")[:40])
    if labs:
        lineas = [f"- {l.codigo} · {l.nombre} ({l.get_estado_display()})" for l in labs]
        partes.append("Laboratorios registrados:\n" + "\n".join(lineas))

    abiertas = list(
        SolicitudAsistencia.objects.filter(estado__in=ABIERTAS)
        .select_related("laboratorio")
        .order_by("-urgente", "-creado_en")[:10]
    )
    if abiertas:
        lineas = []
        for s in abiertas:
            lugar = s.laboratorio.codigo if s.laboratorio else (s.lugar or "sin lugar")
            urg = " [URGENTE]" if s.urgente else ""
            lineas.append(
                f"- {lugar} · {s.get_categoria_display()} · {s.get_estado_display()}{urg}: "
                f"{s.descripcion[:120]}"
            )
        partes.append("Solicitudes de soporte abiertas:\n" + "\n".join(lineas))
    else:
        partes.append("No hay solicitudes de soporte abiertas en este momento.")

    tareas = list(
        Tarea.objects.filter(estado__in=[EstadoTarea.PENDIENTE, EstadoTarea.EN_PROGRESO])
        .filter(responsables=usuario)
        .select_related("laboratorio")
        .order_by("fecha_limite")[:10]
    )
    if tareas:
        lineas = []
        for t in tareas:
            lab = f" · {t.laboratorio.codigo}" if t.laboratorio else ""
            lim = f" · vence {t.fecha_limite:%d/%m}" if t.fecha_limite else ""
            lineas.append(f"- {t.titulo}{lab} · {t.get_estado_display()} ({t.progreso}%){lim}")
        partes.append("Tus tareas pendientes:\n" + "\n".join(lineas))

    return "\n\n".join(partes)


def _instruccion_sistema(usuario, contexto: str) -> str:
    nombre = getattr(usuario, "nombres", "") or "auxiliar"
    return (
        "Eres el asistente virtual del sistema «Laboratorios FICCT», que ayuda a los "
        "auxiliares de los laboratorios de cómputo de la FICCT (UAGRM, Santa Cruz, Bolivia).\n"
        f"Hablas con {nombre}, que es auxiliar. Tuteas, respondes en español, de forma breve, "
        "clara y práctica.\n\n"
        "Qué haces:\n"
        "- Orientas sobre procedimientos operativos y sobre cómo atender las solicitudes de soporte.\n"
        "- Ayudas a resolver problemas técnicos frecuentes (equipos, proyector/audio, red, software, "
        "apertura/cierre de aulas).\n"
        "- Consultas la información del sistema que te paso más abajo (laboratorios, solicitudes "
        "abiertas, tareas) para dar respuestas concretas.\n"
        "- Ayudas a redactar incidencias o entradas de bitácora cuando te lo piden. Como no puedes "
        "guardar datos tú mismo, cuando el auxiliar quiera registrar algo, redáctale el texto y dile "
        "en qué módulo guardarlo (Bitácora para mantenimientos/fallas/revisiones; Asistencia técnica "
        "para tomar una solicitud; Objetos perdidos para un objeto).\n\n"
        "Reglas:\n"
        "- Cíñete al ámbito de los laboratorios y del sistema. Si te preguntan algo totalmente ajeno, "
        "dilo con amabilidad y reencauza.\n"
        "- No inventes datos: si algo no está en el contexto ni te lo dieron, dilo.\n"
        "- No reveles contraseñas ni credenciales de los laboratorios.\n\n"
        "=== Información actual del sistema ===\n" + contexto
    )


# ── Preparación por proveedor ────────────────────────────────────────────────

def _preparar_groq(sistema: str, historial, mensaje: str):
    mensajes = [{"role": "system", "content": sistema}]
    for m in (historial or [])[-settings.ASISTENTE_MAX_HISTORIAL:]:
        texto = (m.get("texto") or "").strip()
        if texto:
            rol = "assistant" if m.get("rol") == "asistente" else "user"
            mensajes.append({"role": rol, "content": texto})
    mensajes.append({"role": "user", "content": mensaje})

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {_api_key()}",
        "User-Agent": _USER_AGENT,
    }
    cuerpo = {"model": _modelo(), "messages": mensajes, "temperature": 0.4, "max_tokens": 800}
    return url, headers, cuerpo


def _extraer_groq(data) -> str:
    try:
        return (data["choices"][0]["message"]["content"] or "").strip()
    except (KeyError, IndexError):
        return ""


def _preparar_gemini(sistema: str, historial, mensaje: str):
    contenidos = []
    for m in (historial or [])[-settings.ASISTENTE_MAX_HISTORIAL:]:
        texto = (m.get("texto") or "").strip()
        if texto:
            rol = "model" if m.get("rol") == "asistente" else "user"
            contenidos.append({"role": rol, "parts": [{"text": texto}]})
    contenidos.append({"role": "user", "parts": [{"text": mensaje}]})

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{_modelo()}:generateContent?key={_api_key()}"
    )
    headers = {"Content-Type": "application/json", "User-Agent": _USER_AGENT}
    cuerpo = {
        "systemInstruction": {"parts": [{"text": sistema}]},
        "contents": contenidos,
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 800},
    }
    return url, headers, cuerpo


def _extraer_gemini(data) -> str:
    try:
        partes = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in partes).strip()
    except (KeyError, IndexError):
        return ""


# ── Respuesta (con reintentos ante saturación) ───────────────────────────────

def responder(usuario, mensaje: str, historial=None) -> str:
    """Devuelve la respuesta del asistente a un mensaje del auxiliar."""
    mensaje = (mensaje or "").strip()
    if not mensaje:
        return "Escribe tu consulta y te ayudo."

    if not asistente_disponible():
        return (
            "El asistente todavía no está configurado. Pídele al administrador que agregue "
            "la clave del servicio para activarlo."
        )

    try:
        contexto = construir_contexto(usuario)
    except Exception:
        contexto = "No se pudo cargar el contexto del sistema en este momento."
    sistema = _instruccion_sistema(usuario, contexto)

    if _proveedor() == "gemini":
        url, headers, cuerpo = _preparar_gemini(sistema, historial, mensaje)
        extraer = _extraer_gemini
    else:
        url, headers, cuerpo = _preparar_groq(sistema, historial, mensaje)
        extraer = _extraer_groq

    intentos = max(1, settings.ASISTENTE_INTENTOS)
    saturado = "El asistente está con mucha demanda ahora mismo. Prueba de nuevo en unos segundos."
    no_disponible = "El asistente no está disponible en este momento. Inténtalo de nuevo en un rato."

    for intento in range(1, intentos + 1):
        try:
            resp = requests.post(url, json=cuerpo, headers=headers, timeout=settings.ASISTENTE_TIMEOUT)
        except requests.RequestException:
            if intento < intentos:
                time.sleep(1.5 * intento)
                continue
            return "No pude conectarme con el asistente. Revisa tu conexión e inténtalo de nuevo."

        # 429 (límite) o 503 (saturado): esperar un poco y reintentar.
        if resp.status_code in (429, 503):
            if intento < intentos:
                time.sleep(1.5 * intento)
                continue
            return saturado
        if resp.status_code >= 400:
            return no_disponible
        try:
            data = resp.json()
        except ValueError:
            return no_disponible
        texto = extraer(data)
        return texto or "No tengo una respuesta para eso. ¿Puedes darme más detalles?"

    return saturado
