import { Body1, Button, Spinner, Textarea, makeStyles, tokens } from "@fluentui/react-components";
import { useEffect, useRef, useState } from "react";

import { api } from "../../api/client";
import { ENDPOINTS } from "../../api/endpoints";
import { IconoEnviar } from "../../components/iconos/iconos";
import { EncabezadoPagina } from "../../components/layout/EncabezadoPagina";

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

const useEstilos = makeStyles({
  raiz: {
    display: "flex",
    flexDirection: "column",
    height: "100%",
    minHeight: 0,
  },
  conversacion: {
    flex: 1,
    overflowY: "auto",
    display: "flex",
    flexDirection: "column",
    gap: "12px",
    padding: "16px 4px",
  },
  fila: {
    display: "flex",
    width: "100%",
  },
  filaUsuario: { justifyContent: "flex-end" },
  filaAsistente: { justifyContent: "flex-start" },
  burbuja: {
    maxWidth: "min(680px, 80%)",
    padding: "10px 14px",
    borderRadius: tokens.borderRadiusXLarge,
    whiteSpace: "pre-wrap",
    wordBreak: "break-word",
    lineHeight: "1.45",
  },
  burbujaUsuario: {
    backgroundColor: tokens.colorBrandBackground2,
    color: tokens.colorNeutralForeground1,
    borderBottomRightRadius: tokens.borderRadiusSmall,
  },
  burbujaAsistente: {
    backgroundColor: tokens.colorNeutralBackground3,
    borderBottomLeftRadius: tokens.borderRadiusSmall,
  },
  escribiendo: {
    display: "flex",
    alignItems: "center",
    gap: "8px",
    color: tokens.colorNeutralForeground3,
  },
  barra: {
    display: "flex",
    alignItems: "flex-end",
    gap: "8px",
    paddingTop: "12px",
    borderTop: `1px solid ${tokens.colorNeutralStroke2}`,
  },
  entrada: { flex: 1 },
});

export function AsistentePage() {
  const estilos = useEstilos();
  const [mensajes, setMensajes] = useState<Mensaje[]>([BIENVENIDA]);
  const [entrada, setEntrada] = useState("");
  const [enviando, setEnviando] = useState(false);
  const finRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    finRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [mensajes, enviando]);

  const enviar = async () => {
    const texto = entrada.trim();
    if (!texto || enviando) return;
    const historial = mensajes.filter((m) => m !== BIENVENIDA);
    const nuevos: Mensaje[] = [...mensajes, { rol: "usuario", texto }];
    setMensajes(nuevos);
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
        {
          rol: "asistente",
          texto: "No pude responder en este momento. Inténtalo de nuevo en un rato.",
        },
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

  return (
    <div className={estilos.raiz}>
      <EncabezadoPagina
        seccion="Operación"
        titulo="Asistente"
        descripcion="Pregunta en lenguaje natural sobre los laboratorios, el soporte y los procedimientos. Las respuestas son orientativas."
      />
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
          resize="vertical"
          disabled={enviando}
        />
        <Button
          appearance="primary"
          icon={<IconoEnviar />}
          disabled={enviando || !entrada.trim()}
          onClick={() => void enviar()}
        >
          Enviar
        </Button>
      </div>
    </div>
  );
}
