/**
 * Dibuja un resultado de reporte: tarjetas KPI, gráficos y la tabla de datos.
 *
 * La tabla es propia del módulo (no la `TablaDatos` general) porque aquí las
 * columnas vienen tipadas desde el backend y se pueden formatear solas: los
 * números van alineados a la derecha con cifras tabulares, los porcentajes
 * llevan una barrita de fondo que deja ver el peso de cada fila de un vistazo,
 * y las columnas numéricas suman al pie.
 */
import { Caption1, makeStyles, mergeClasses, tokens } from "@fluentui/react-components";

import { fuentes } from "../../app/tema";
import type { Celda, ColumnaDTO, DatosReporte, TipoColumna } from "./api";
import { Grafico } from "./Graficos";
import { TarjetasKpi } from "./TarjetasKpi";

const useEstilos = makeStyles({
  raiz: { display: "flex", flexDirection: "column", gap: "20px" },
  grilla: {
    display: "grid",
    gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
    gap: "16px",
    alignItems: "stretch",
    "@media (max-width: 900px)": { gridTemplateColumns: "1fr" },
  },
  anchoCompleto: { gridColumn: "1 / -1" },

  // ── Tabla ──
  tarjetaTabla: {
    backgroundColor: tokens.colorNeutralBackground1,
    border: `1px solid ${tokens.colorNeutralStroke2}`,
    borderRadius: tokens.borderRadiusLarge,
    overflow: "hidden",
  },
  cabeceraTabla: {
    display: "flex",
    alignItems: "baseline",
    justifyContent: "space-between",
    gap: "12px",
    padding: "13px 16px 11px",
    borderBottom: `1px solid ${tokens.colorNeutralStroke2}`,
  },
  tituloTabla: {
    fontFamily: fuentes.titulos,
    fontSize: "18px",
    fontWeight: tokens.fontWeightSemibold,
    color: tokens.colorNeutralForeground1,
  },
  conteo: { color: tokens.colorNeutralForeground3 },
  marco: { overflow: "auto", maxHeight: "560px" },
  tabla: {
    width: "100%",
    borderCollapse: "collapse",
    fontSize: "13.5px",
  },
  th: {
    position: "sticky",
    top: 0,
    zIndex: 1,
    backgroundColor: tokens.colorNeutralBackground2,
    textAlign: "left",
    fontSize: "11.5px",
    letterSpacing: "0.04em",
    textTransform: "uppercase",
    fontWeight: tokens.fontWeightSemibold,
    color: tokens.colorNeutralForeground3,
    padding: "9px 14px",
    borderBottom: `1px solid ${tokens.colorNeutralStroke2}`,
    whiteSpace: "nowrap",
  },
  thNum: { textAlign: "right" },
  td: {
    padding: "8px 14px",
    borderBottom: `1px solid ${tokens.colorNeutralBackground3}`,
    color: tokens.colorNeutralForeground2,
    verticalAlign: "middle",
  },
  tdNum: {
    textAlign: "right",
    fontVariantNumeric: "tabular-nums",
    fontFeatureSettings: '"tnum"',
    whiteSpace: "nowrap",
  },
  fila: {
    ":hover": { backgroundColor: tokens.colorNeutralBackground1Hover },
  },
  cebra: { backgroundColor: tokens.colorNeutralBackground2 },
  // Celda de porcentaje: el valor sobre una barrita de fondo.
  celdaPct: { position: "relative", minWidth: "96px" },
  barraPct: {
    position: "absolute",
    left: "6px",
    right: "6px",
    bottom: "4px",
    height: "3px",
    borderRadius: tokens.borderRadiusCircular,
    backgroundColor: tokens.colorNeutralBackground4,
    overflow: "hidden",
  },
  rellenoPct: {
    height: "100%",
    borderRadius: tokens.borderRadiusCircular,
    backgroundColor: tokens.colorBrandForeground1,
  },
  totales: {
    backgroundColor: tokens.colorNeutralBackground2,
    fontWeight: tokens.fontWeightSemibold,
    color: tokens.colorNeutralForeground1,
  },
  tdTotal: {
    padding: "10px 14px",
    borderTop: `1.5px solid ${tokens.colorNeutralStroke2}`,
    whiteSpace: "nowrap",
  },
  vacio: {
    padding: "40px 16px",
    textAlign: "center",
    color: tokens.colorNeutralForeground3,
  },
});

const NUMERICAS: TipoColumna[] = ["numero", "porcentaje", "duracion"];

const nf = new Intl.NumberFormat("es-BO", { maximumFractionDigits: 1 });

function esNumerica(tipo: TipoColumna): boolean {
  return NUMERICAS.includes(tipo);
}

/** Minutos → "2 h 15 min". El backend a veces ya manda el texto hecho. */
function duracion(minutos: number): string {
  if (!minutos) return "—";
  const h = Math.floor(minutos / 60);
  const m = Math.round(minutos % 60);
  return h ? `${h} h ${m} min` : `${m} min`;
}

function textoCelda(valor: Celda, tipo: TipoColumna): string {
  if (valor === null || valor === undefined || valor === "") return "—";
  if (typeof valor === "boolean") return valor ? "Sí" : "No";
  if (typeof valor === "number") {
    if (tipo === "porcentaje") return `${nf.format(valor)}%`;
    if (tipo === "duracion") return duracion(valor);
    return nf.format(valor);
  }
  return String(valor);
}

export function ResultadoReporte({ datos, mostrarTabla = true }: { datos: DatosReporte; mostrarTabla?: boolean }) {
  const estilos = useEstilos();

  return (
    <div className={estilos.raiz}>
      <TarjetasKpi kpis={datos.kpis} />

      {datos.graficos.length > 0 && (
        <div className={estilos.grilla}>
          {datos.graficos.map((g, i) => (
            <div key={i} className={g.ancho >= 2 ? estilos.anchoCompleto : undefined}>
              <Grafico grafico={g} />
            </div>
          ))}
        </div>
      )}

      {mostrarTabla && datos.columnas.length > 0 && (
        <TablaReporte columnas={datos.columnas} filas={datos.filas} estilos={estilos} />
      )}
    </div>
  );
}

function TablaReporte({
  columnas,
  filas,
  estilos,
}: {
  columnas: ColumnaDTO[];
  filas: Celda[][];
  estilos: ReturnType<typeof useEstilos>;
}) {
  // Tope de cada columna de porcentaje, para dimensionar la barrita de fondo.
  const topes = columnas.map((c, i) =>
    c.tipo === "porcentaje"
      ? Math.max(100, ...filas.map((f) => (typeof f[i] === "number" ? (f[i] as number) : 0)))
      : 0,
  );

  // Totales: solo de las columnas de conteo, donde sumar sí significa algo.
  // Sumar porcentajes o promedios daría un número sin sentido.
  const totales = columnas.map((c, i) =>
    c.tipo === "numero"
      ? filas.reduce((suma, f) => suma + (typeof f[i] === "number" ? (f[i] as number) : 0), 0)
      : null,
  );
  const hayTotales = totales.some((t) => t !== null && t !== 0) && filas.length > 1;

  return (
    <div className={estilos.tarjetaTabla}>
      <div className={estilos.cabeceraTabla}>
        <span className={estilos.tituloTabla}>Datos del reporte</span>
        <Caption1 className={estilos.conteo}>
          {filas.length === 1 ? "1 fila" : `${nf.format(filas.length)} filas`}
        </Caption1>
      </div>

      {filas.length === 0 ? (
        <div className={estilos.vacio}>Este reporte no devolvió filas para los filtros elegidos.</div>
      ) : (
        <div className={estilos.marco}>
          <table className={estilos.tabla}>
            <thead>
              <tr>
                {columnas.map((c) => (
                  <th
                    key={c.clave}
                    className={mergeClasses(estilos.th, esNumerica(c.tipo) && estilos.thNum)}
                    scope="col"
                  >
                    {c.titulo}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filas.map((fila, fi) => (
                <tr key={fi} className={mergeClasses(estilos.fila, fi % 2 === 1 && estilos.cebra)}>
                  {columnas.map((c, ci) => {
                    const valor = fila[ci];
                    const numerica = esNumerica(c.tipo);
                    const pct =
                      c.tipo === "porcentaje" && typeof valor === "number" && topes[ci] > 0
                        ? Math.max(0, Math.min(100, (100 * valor) / topes[ci]))
                        : null;
                    return (
                      <td
                        key={c.clave}
                        className={mergeClasses(
                          estilos.td,
                          numerica && estilos.tdNum,
                          pct !== null && estilos.celdaPct,
                        )}
                      >
                        {textoCelda(valor, c.tipo)}
                        {pct !== null && (
                          <span className={estilos.barraPct} aria-hidden="true">
                            <span className={estilos.rellenoPct} style={{ width: `${pct}%` }} />
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
            {hayTotales && (
              <tfoot>
                <tr className={estilos.totales}>
                  {columnas.map((c, ci) => (
                    <td
                      key={c.clave}
                      className={mergeClasses(
                        estilos.tdTotal,
                        esNumerica(c.tipo) && estilos.tdNum,
                      )}
                    >
                      {ci === 0 ? "Total" : totales[ci] !== null ? nf.format(totales[ci] as number) : ""}
                    </td>
                  ))}
                </tr>
              </tfoot>
            )}
          </table>
        </div>
      )}
    </div>
  );
}
