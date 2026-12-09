/**
 * Tarjetas resumen (KPI).
 *
 * Hay dos presentaciones y se eligen solas:
 * - Compacta: la de siempre, para los reportes del catálogo (valor + etiqueta).
 * - Ejecutiva: cuando el backend manda extras (unidad, detalle, tendencia,
 *   progreso, insignia). Es la del tablero y la del pronóstico.
 */
import { Caption1, makeStyles, mergeClasses, tokens } from "@fluentui/react-components";
import type { CSSProperties, ReactElement } from "react";

import { fuentes } from "../../app/tema";
import {
  IconoAsistencia,
  IconoAviso,
  IconoBitacora,
  IconoBuscar,
  IconoCampana,
  IconoCheck,
  IconoElementos,
  IconoEtiqueta,
  IconoHistorial,
  IconoHorarios,
  IconoInventario,
  IconoLaboratorios,
  IconoLlave,
  IconoMarcaciones,
  IconoObjetos,
  IconoPersona,
  IconoReloj,
  IconoReportes,
  IconoReservas,
  IconoRespaldos,
  IconoRevisiones,
  IconoTareas,
  IconoUbicacion,
  IconoUsuarios,
  IconoVerificar,
} from "../../components/iconos/iconos";
import type { KpiDTO, Tono } from "./api";

/** Clave que manda el backend en `KPI.icono` → icono que se dibuja. */
const ICONOS: Record<string, () => ReactElement> = {
  bitacora: () => <IconoBitacora />,
  buscar: () => <IconoBuscar />,
  calendario: () => <IconoHorarios />,
  check: () => <IconoCheck />,
  equipos: () => <IconoLaboratorios />,
  etiqueta: () => <IconoEtiqueta />,
  historial: () => <IconoHistorial />,
  incidencias: () => <IconoAviso />,
  inventario: () => <IconoInventario />,
  llave: () => <IconoLlave />,
  notificaciones: () => <IconoCampana />,
  objetos: () => <IconoObjetos />,
  ocupacion: () => <IconoReportes />,
  persona: () => <IconoPersona />,
  personas: () => <IconoUsuarios />,
  puntualidad: () => <IconoMarcaciones />,
  reloj: () => <IconoReloj />,
  reservas: () => <IconoReservas />,
  respaldos: () => <IconoRespaldos />,
  revisiones: () => <IconoRevisiones />,
  soporte: () => <IconoAsistencia />,
  software: () => <IconoElementos />,
  tareas: () => <IconoTareas />,
  ubicacion: () => <IconoUbicacion />,
  verificar: () => <IconoVerificar />,
};

const useEstilos = makeStyles({
  // ── Compacta (reportes del catálogo) ──
  grilla: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))",
    gap: "1.5px",
    backgroundColor: tokens.colorNeutralStroke2,
    border: `1.5px solid ${tokens.colorNeutralStroke2}`,
    borderRadius: tokens.borderRadiusLarge,
    overflow: "hidden",
  },
  celda: {
    backgroundColor: tokens.colorNeutralBackground1,
    padding: "12px 18px 14px",
    display: "flex",
    flexDirection: "column",
    gap: "2px",
    minWidth: 0,
  },
  valor: {
    fontFamily: fuentes.titulos,
    fontWeight: tokens.fontWeightSemibold,
    fontSize: "36px",
    lineHeight: "38px",
    color: tokens.colorNeutralForeground1,
  },
  etiqueta: {
    display: "flex",
    alignItems: "center",
    gap: "8px",
    color: tokens.colorNeutralForeground3,
  },
  marca: { flexShrink: 0, width: "8px", height: "8px" },

  // ── Ejecutiva (tablero / pronóstico) ──
  // El número de columnas lo fija la tarjeta según cuántos KPI haya (`--cols`),
  // para que no quede una tarjeta suelta en la última fila. En pantallas
  // angostas manda la media query.
  grillaRica: {
    display: "grid",
    gridTemplateColumns: "repeat(var(--cols, 3), minmax(0, 1fr))",
    gap: "14px",
    "@media (max-width: 1150px)": { gridTemplateColumns: "repeat(2, minmax(0, 1fr))" },
    "@media (max-width: 640px)": { gridTemplateColumns: "1fr" },
  },
  tarjeta: {
    backgroundColor: tokens.colorNeutralBackground1,
    border: `1px solid ${tokens.colorNeutralStroke2}`,
    borderRadius: tokens.borderRadiusLarge,
    padding: "14px 16px 12px",
    display: "flex",
    flexDirection: "column",
    gap: "2px",
    minWidth: 0,
    position: "relative",
    overflow: "hidden",
    transition: "border-color 140ms ease, box-shadow 140ms ease",
    ":hover": {
      borderColor: tokens.colorNeutralStroke1,
      boxShadow: tokens.shadow4,
    },
  },
  // Filete de color a la izquierda, como la pestaña de un plano.
  filete: {
    position: "absolute",
    left: 0,
    top: 0,
    bottom: 0,
    width: "3px",
  },
  cabecera: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: "8px",
    marginBottom: "6px",
  },
  chip: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    width: "30px",
    height: "30px",
    borderRadius: tokens.borderRadiusMedium,
    flexShrink: 0,
  },
  insignia: {
    fontSize: "10.5px",
    fontWeight: tokens.fontWeightSemibold,
    letterSpacing: "0.04em",
    textTransform: "uppercase",
    padding: "3px 8px",
    borderRadius: tokens.borderRadiusCircular,
    whiteSpace: "nowrap",
  },
  filaValor: {
    display: "flex",
    alignItems: "baseline",
    gap: "5px",
    minWidth: 0,
  },
  valorGrande: {
    fontFamily: fuentes.titulos,
    fontWeight: tokens.fontWeightSemibold,
    fontSize: "40px",
    lineHeight: "40px",
    color: tokens.colorNeutralForeground1,
    fontVariantNumeric: "tabular-nums",
    overflow: "hidden",
    textOverflow: "ellipsis",
    whiteSpace: "nowrap",
  },
  unidad: {
    fontFamily: fuentes.titulos,
    fontSize: "18px",
    fontWeight: tokens.fontWeightRegular,
    color: tokens.colorNeutralForeground3,
  },
  rotulo: {
    color: tokens.colorNeutralForeground2,
    fontWeight: tokens.fontWeightSemibold,
    marginTop: "2px",
  },
  detalle: { color: tokens.colorNeutralForeground3 },
  contexto: { color: tokens.colorNeutralForeground4 },
  tendencia: {
    display: "flex",
    alignItems: "center",
    gap: "5px",
    marginTop: "7px",
  },
  flecha: {
    fontSize: "11px",
    fontWeight: tokens.fontWeightSemibold,
    fontVariantNumeric: "tabular-nums",
  },
  barra: {
    marginTop: "10px",
    height: "5px",
    borderRadius: tokens.borderRadiusCircular,
    backgroundColor: tokens.colorNeutralBackground4,
    overflow: "hidden",
  },
  relleno: {
    height: "100%",
    borderRadius: tokens.borderRadiusCircular,
    transition: "width 420ms cubic-bezier(0.22, 1, 0.36, 1)",
  },

  // Colores por tono
  exito: { backgroundColor: tokens.colorPaletteGreenForeground1 },
  aviso: { backgroundColor: tokens.colorPaletteMarigoldForeground1 },
  peligro: { backgroundColor: tokens.colorPaletteRedForeground1 },
  info: { backgroundColor: tokens.colorBrandForeground1 },
  marca: { backgroundColor: tokens.colorBrandForeground1 },
  neutro: { backgroundColor: tokens.colorNeutralForeground4 },

  chipExito: { backgroundColor: tokens.colorPaletteGreenBackground2, color: tokens.colorPaletteGreenForeground1 },
  chipAviso: { backgroundColor: tokens.colorPaletteMarigoldBackground2, color: tokens.colorPaletteMarigoldForeground1 },
  chipPeligro: { backgroundColor: tokens.colorPaletteRedBackground2, color: tokens.colorPaletteRedForeground1 },
  chipInfo: { backgroundColor: tokens.colorBrandBackground2, color: tokens.colorBrandForeground1 },
  chipNeutro: { backgroundColor: tokens.colorNeutralBackground4, color: tokens.colorNeutralForeground3 },

  subeBien: { color: tokens.colorPaletteGreenForeground1 },
  subeMal: { color: tokens.colorPaletteRedForeground1 },
  sinCambio: { color: tokens.colorNeutralForeground3 },
});

type Estilos = ReturnType<typeof useEstilos>;

function claseFondo(estilos: Estilos, tono: Tono): string {
  return estilos[tono] ?? estilos.neutro;
}

function claseChip(estilos: Estilos, tono: Tono): string {
  switch (tono) {
    case "exito":
      return estilos.chipExito;
    case "aviso":
      return estilos.chipAviso;
    case "peligro":
      return estilos.chipPeligro;
    case "info":
    case "marca":
      return estilos.chipInfo;
    default:
      return estilos.chipNeutro;
  }
}

/** Achica la cifra cuando el valor es un texto largo (un nombre, un laboratorio),
 *  para que no se corte con puntos suspensivos. */
function tamanoValor(valor: string): CSSProperties | undefined {
  const n = valor.length;
  if (n <= 7) return undefined; // cifras: se quedan con los 40px del estilo
  if (n <= 11) return { fontSize: "29px", lineHeight: "40px" };
  if (n <= 16) return { fontSize: "23px", lineHeight: "40px" };
  return { fontSize: "19px", lineHeight: "38px", whiteSpace: "normal" };
}

/** Columnas que reparten los KPI sin dejar una tarjeta suelta en la última fila. */
function columnas(n: number): number {
  if (n <= 4) return n;
  if (n % 3 === 0) return 3;
  if (n % 4 === 0) return 4;
  return n % 3 >= n % 4 ? 3 : 4;
}

/** Una tarjeta es «rica» si el backend mandó alguno de los campos nuevos. */
function esRica(k: KpiDTO): boolean {
  return Boolean(
    k.unidad || k.detalle || k.contexto || k.insignia || k.icono ||
    k.progreso != null || k.tendencia != null,
  );
}

export function TarjetasKpi({ kpis }: { kpis: KpiDTO[] }) {
  const estilos = useEstilos();
  if (!kpis.length) return null;

  if (kpis.some(esRica)) {
    return (
      <div
        className={estilos.grillaRica}
        style={{ "--cols": columnas(kpis.length) } as CSSProperties}
      >
        {kpis.map((k, i) => (
          <TarjetaRica key={i} kpi={k} estilos={estilos} />
        ))}
      </div>
    );
  }

  return (
    <div className={estilos.grilla}>
      {kpis.map((k, i) => (
        <div key={i} className={estilos.celda} title={k.ayuda || undefined}>
          <span className={estilos.valor}>{k.valor}</span>
          <Caption1 className={estilos.etiqueta}>
            <span className={mergeClasses(estilos.marca, claseFondo(estilos, k.tono))} aria-hidden="true" />
            {k.etiqueta}
          </Caption1>
        </div>
      ))}
    </div>
  );
}

function TarjetaRica({ kpi, estilos }: { kpi: KpiDTO; estilos: Estilos }) {
  const Icono = kpi.icono ? ICONOS[kpi.icono] : undefined;
  const progreso = kpi.progreso != null ? Math.max(0, Math.min(100, kpi.progreso)) : null;

  return (
    <div className={estilos.tarjeta} title={kpi.ayuda || undefined}>
      <span className={mergeClasses(estilos.filete, claseFondo(estilos, kpi.tono))} aria-hidden="true" />

      {(Icono || kpi.insignia) && (
        <div className={estilos.cabecera}>
          {Icono ? (
            <span className={mergeClasses(estilos.chip, claseChip(estilos, kpi.tono))} aria-hidden="true">
              <Icono />
            </span>
          ) : (
            <span />
          )}
          {kpi.insignia && (
            <span className={mergeClasses(estilos.insignia, claseChip(estilos, kpi.tono))}>{kpi.insignia}</span>
          )}
        </div>
      )}

      <div className={estilos.filaValor}>
        <span className={estilos.valorGrande} style={tamanoValor(kpi.valor)}>
          {kpi.valor}
        </span>
        {kpi.unidad && <span className={estilos.unidad}>{kpi.unidad}</span>}
      </div>

      <Caption1 className={estilos.rotulo}>{kpi.etiqueta}</Caption1>
      {kpi.detalle && <Caption1 className={estilos.detalle}>{kpi.detalle}</Caption1>}
      {kpi.contexto && <Caption1 className={estilos.contexto}>{kpi.contexto}</Caption1>}

      {kpi.tendencia != null && <Tendencia kpi={kpi} estilos={estilos} />}

      {progreso != null && (
        <div className={estilos.barra} role="presentation">
          <div
            className={mergeClasses(estilos.relleno, claseFondo(estilos, kpi.tono))}
            style={{ width: `${progreso}%` }}
          />
        </div>
      )}
    </div>
  );
}

function Tendencia({ kpi, estilos }: { kpi: KpiDTO; estilos: Estilos }) {
  const valor = kpi.tendencia ?? 0;
  const sube = valor > 0;
  const plano = Math.abs(valor) < 0.05;
  const bueno = kpi.subir_es_bueno !== false;
  const clase = plano ? estilos.sinCambio : (sube === bueno ? estilos.subeBien : estilos.subeMal);
  const flecha = plano ? "—" : sube ? "▲" : "▼";

  return (
    <div className={estilos.tendencia}>
      <span className={mergeClasses(estilos.flecha, clase)}>
        {flecha} {plano ? "0%" : `${Math.abs(valor).toFixed(1)}%`}
      </span>
      {kpi.tendencia_etiqueta && <Caption1 className={estilos.contexto}>{kpi.tendencia_etiqueta}</Caption1>}
    </div>
  );
}
