import { Body1, Button, Spinner, Textarea, makeStyles, tokens } from "@fluentui/react-components";
import { Dismiss20Regular } from "@fluentui/react-icons";
import { useEffect, useRef, useState } from "react";

import { api } from "../../api/client";
import { ENDPOINTS } from "../../api/endpoints";
import { useSesion } from "../../app/sesion";
import { IconoAsistente, IconoEnviar } from "../../components/iconos/iconos";

interface Mensaje {
  rol: "usuario" | "asistente";
  texto: string;
}

const BIENVENIDA: Mensaje = {
  rol: "asistente",
  texto:
    "¡Hola! Soy tu asistente de laboratorios. Puedo orientarte sobre cómo atender una " +
    "solicitud de soporte, resolver problemas frecuentes o consultar información del sistema. " +
    "¿En qué te ayudo?",
};

// La conversación se guarda aquí: sobrevive a la navegación y a un refresco,
// y se borra al cerrar sesión (ver sesion.tsx) o al cerrar la pestaña.
const CLAVE = "labficct.asistente";

function cargar(): { abierto: boolean; mensajes: Mensaje[] } {
  try {
    const crudo = sessionStorage.getItem(CLAVE);
    if (crudo) return JSON.parse(crudo);
  } catch {
    /* sin almacenamiento */
  }
  return { abierto: false, mensajes: [BIENVENIDA] };
}

const useEstilos = makeStyles({
  boton: {
    position: "fixed",
    right: "24px",
    bottom: "24px",
    zIndex: 50,
    width: "56px",
    minWidth: "56px",
    height: "56px",
    borderRadius: "50%",
    boxShadow: tokens.shadow16,
  },
  panel: {
    position: "fixed",
    right: "24px",
    bottom: "24px",
    zIndex: 51,
    width: "min(400px, calc(100vw - 32px))",
    height: "min(560px, calc(100vh - 100px))",
    display: "flex",
    flexDirection: "column",
    backgroundColor: tokens.colorNeutralBackground1,
    borderRadius: tokens.borderRadiusXLarge,
    boxShadow: tokens.shadow28,
    overflow: "hidden",
  },
  cabecera: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: "8px",
    padding: "12px 12px 12px 16px",
    backgroundColor: tokens.colorBrandBackground,
    color: tokens.colorNeutralForegroundOnBrand,
  },
  titulo: { display: "flex", alignItems: "center", gap: "8px", fontWeight: tokens.fontWeightSemibold },
  cerrar: { color: tokens.colorNeutralForegroundOnBrand },
  conversacion: {
    flex: 1,
    overflowY: "auto",
    display: "flex",
    flexDirection: "column",
    gap: "10px",
    padding: "14px",
  },
  fila: { display: "flex", width: "100%" },
  filaUsuario: { justifyContent: "flex-end" },
  filaAsistente: { justifyContent: "flex-start" },
  burbuja: {
    maxWidth: "85%",
    padding: "8px 12px",
    borderRadius: tokens.borderRadiusLarge,
    whiteSpace: "pre-wrap",
    wordBreak: "break-word",
    lineHeight: "1.4",
  },
  burbujaUsuario: {
    backgroundColor: tokens.colorBrandBackground2,
    borderBottomRightRadius: tokens.borderRadiusSmall,
  },
  burbujaAsistente: {
    backgroundColor: tokens.colorNeutralBackground3,
    borderBottomLeftRadius: tokens.borderRadiusSmall,
  },
  escribiendo: { display: "flex", alignItems: "center", gap: "8px", color: tokens.colorNeutralForeground3 },
  barra: {
    display: "flex",
    alignItems: "flex-end",
    gap: "8px",
    padding: "10px",
    borderTop: `1px solid ${tokens.colorNeutralStroke2}`,
  },
  entrada: { flex: 1 },
});

export function AsistenteFlotante() {
  const estilos = useEstilos();
  const { puede } = useSesion();
  const inicial = useRef(cargar());
  const [abierto, setAbierto] = useState(inicial.current.abierto);
  const [mensajes, setMensajes] = useState<Mensaje[]>(inicial.current.mensajes);
  const [entrada, setEntrada] = useState("");
  const [enviando, setEnviando] = useState(false);
  const finRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    try {
      sessionStorage.setItem(CLAVE, JSON.stringify({ abierto, mensajes }));
    } catch {
      /* sin almacenamiento */
    }
  }, [abierto, mensajes]);

  useEffect(() => {
    if (abierto) finRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [mensajes, enviando, abierto]);

  if (!puede("asistente.usar")) return null;

  const enviar = async () => {
    const texto = entrada.trim();
    if (!texto || enviando) return;
    const historial = mensajes.filter((m) => m.texto !== BIENVENIDA.texto);
    setMensajes((m) => [...m, { rol: "usuario", texto }]);
    setEntrada("");
    setEnviando(true);
    try {
      const { data } = await api.post<{ respuesta: string }>(
        ENDPOINTS.asistente.consultar,
        { mensaje: texto, historial },
        { timeout: 70_000 },
      );
      setMensajes((m) => [...m, { rol: "asistente", texto: data.respuesta }]);
    } catch {
      setMensajes((m) => [
        ...m,
        { rol: "asistente", texto: "No pude responder en este momento. Inténtalo de nuevo en un rato." },
      ]);
    } finally {
      setEnviando(false);
    }
  };

  const alTeclear = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void enviar();
    }
  };

  if (!abierto) {
    return (
      <Button
        appearance="primary"
        className={estilos.boton}
        icon={<IconoAsistente />}
        title="Asistente"
        aria-label="Abrir asistente"
        onClick={() => setAbierto(true)}
      />
    );
  }

  return (
    <div className={estilos.panel} role="dialog" aria-label="Asistente">
      <div className={estilos.cabecera}>
        <span className={estilos.titulo}>
          <IconoAsistente /> Asistente
        </span>
        <Button
          appearance="transparent"
          className={estilos.cerrar}
          icon={<Dismiss20Regular />}
          aria-label="Cerrar"
          onClick={() => setAbierto(false)}
        />
      </div>
      <div className={estilos.conversacion}>
        {mensajes.map((m, i) => (
          <div
            key={i}
            className={`${estilos.fila} ${m.rol === "usuario" ? estilos.filaUsuario : estilos.filaAsistente}`}
          >
            <Body1
              className={`${estilos.burbuja} ${
                m.rol === "usuario" ? estilos.burbujaUsuario : estilos.burbujaAsistente
              }`}
            >
              {m.texto}
            </Body1>
          </div>
        ))}
        {enviando && (
          <div className={`${estilos.fila} ${estilos.filaAsistente}`}>
            <div className={`${estilos.burbuja} ${estilos.burbujaAsistente} ${estilos.escribiendo}`}>
              <Spinner size="tiny" /> Pensando…
            </div>
          </div>
        )}
        <div ref={finRef} />
      </div>
      <div className={estilos.barra}>
        <Textarea
          className={estilos.entrada}
          value={entrada}
          onChange={(_, d) => setEntrada(d.value)}
          onKeyDown={alTeclear}
          placeholder="Escribe tu consulta…"
          resize="none"
          disabled={enviando}
        />
        <Button
          appearance="primary"
          icon={<IconoEnviar />}
          aria-label="Enviar"
          disabled={enviando || !entrada.trim()}
          onClick={() => void enviar()}
        />
      </div>
    </div>
  );
}
