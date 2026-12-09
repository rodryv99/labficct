/**
 * Gráficos del módulo de reportes, dibujados como SVG propio (sin dependencias
 * nuevas). Siguen la identidad «plano de laboratorio»: tinta azul, líneas finas,
 * cifras en Barlow Condensed y rejilla tenue.
 *
 * Tipos: barras, barras apiladas, barras horizontales, líneas, área (con línea
 * de referencia), pastel, dona y mapa de calor con escala de saturación.
 *
 * Cada forma lleva un <title> para que el navegador muestre el dato al pasar el
 * mouse, y un realce al pasar por encima.
 */
import { Caption1, Subtitle2, makeStyles, tokens } from "@fluentui/react-components";

import { fuentes } from "../../app/tema";
import type { GraficoDTO } from "./api";

export const PALETA = [
  "#0969c3",
  "#22A34A",
  "#F89000",
  "#E3001B",
  "#8E44AD",
  "#16A6A6",
  "#E86A17",
  "#7F8C8D",
  "#2F7DE1",
  "#B5179E",
];

export function colorSerie(i: number): string {
  return PALETA[i % PALETA.length];
}

/** Escala de saturación del mapa de calor: de azul tenue a rojo. */
const ESCALA_SEMAFORO = [
  { hasta: 25, fondo: "#D7E7F7", texto: "#17365C" },
  { hasta: 45, fondo: "#9DC6EA", texto: "#12294A" },
  { hasta: 60, fondo: "#F2CE73", texto: "#4A3708" },
  { hasta: 75, fondo: "#EDA23F", texto: "#3D2606" },
  { hasta: 90, fondo: "#E2743C", texto: "#FFFFFF" },
  { hasta: 101, fondo: "#CE332E", texto: "#FFFFFF" },
];

function tonoSemaforo(pct: number) {
  for (const paso of ESCALA_SEMAFORO) {
    if (pct < paso.hasta) return paso;
  }
  return ESCALA_SEMAFORO[ESCALA_SEMAFORO.length - 1];
}

const W = 760;
const H = 430;
const H_ALTO = 470; // mapas de calor y barras horizontales largas
const M = { izq: 60, arriba: 16, der: 24, abajo: 56 };

const useEstilos = makeStyles({
  tarjeta: {
    backgroundColor: tokens.colorNeutralBackground1,
    border: `1px solid ${tokens.colorNeutralStroke2}`,
    borderRadius: tokens.borderRadiusLarge,
    padding: "16px 18px 14px",
    display: "flex",
    flexDirection: "column",
    gap: "2px",
    minWidth: 0,
    height: "100%",
    boxSizing: "border-box",
  },
  titulo: {
    color: tokens.colorNeutralForeground1,
    fontFamily: fuentes.titulos,
    fontSize: "19px",
    letterSpacing: "0.01em",
  },
  subtitulo: {
    color: tokens.colorNeutralForeground3,
    marginBottom: "6px",
  },
  svg: {
    width: "100%",
    height: "auto",
    display: "block",
    marginTop: "4px",
    fontVariantNumeric: "tabular-nums",
  },
  forma: {
    transition: "opacity 120ms ease",
    ":hover": { opacity: 0.82 },
  },
  vacio: {
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    minHeight: "180px",
    color: tokens.colorNeutralForeground3,
  },
  escala: {
    display: "flex",
    alignItems: "center",
    gap: "8px",
    marginTop: "10px",
    color: tokens.colorNeutralForeground3,
  },
  tiras: { display: "flex", gap: "2px" },
  tira: { width: "22px", height: "9px", borderRadius: "2px" },
});

// ── Formato de valores ──────────────────────────────────

function fmt(valor: number, formato: string | undefined): string {
  const n = Number.isInteger(valor) ? String(valor) : valor.toFixed(1);
  switch (formato) {
    case "porcentaje":
      return `${n}%`;
    case "horas":
      return `${n} h`;
    case "minutos":
      return `${n} min`;
    default:
      return n;
  }
}

/** Alto del lienzo: los mapas de calor y las barras horizontales crecen con sus filas.
 *
 * A media columna el gráfico conserva el alto estándar para que quede a la par
 * del gráfico vecino; a fila completa se ajusta a lo que necesite. */
function altoDe(g: GraficoDTO): number {
  if (g.tipo === "heatmap") return Math.min(H_ALTO, Math.max(230, 78 + g.filas.length * 46));
  if (g.tipo === "barras_h") {
    const necesario = 46 + g.etiquetas.length * 38;
    return g.ancho >= 2 ? Math.max(220, necesario) : Math.max(H, necesario);
  }
  return H;
}

export function Grafico({ grafico }: { grafico: GraficoDTO }) {
  const estilos = useEstilos();
  const vacio = estaVacio(grafico);
  const alto = altoDe(grafico);

  return (
    <div className={estilos.tarjeta}>
      <Subtitle2 className={estilos.titulo}>{grafico.titulo}</Subtitle2>
      {grafico.subtitulo && <Caption1 className={estilos.subtitulo}>{grafico.subtitulo}</Caption1>}
      {vacio ? (
        <div className={estilos.vacio}>Sin datos para mostrar.</div>
      ) : (
        <>
          <svg viewBox={`0 0 ${W} ${alto}`} className={estilos.svg} role="img" aria-label={grafico.titulo}>
            <Cuerpo grafico={grafico} clase={estilos.forma} alto={alto} />
          </svg>
          {grafico.tipo === "heatmap" && grafico.escala === "semaforo" && <EscalaColor />}
        </>
      )}
    </div>
  );
}

function EscalaColor() {
  const estilos = useEstilos();
  return (
    <div className={estilos.escala}>
      <Caption1>Baja demanda (&lt;45%)</Caption1>
      <div className={estilos.tiras}>
        {ESCALA_SEMAFORO.map((paso) => (
          <span key={paso.hasta} className={estilos.tira} style={{ backgroundColor: paso.fondo }} />
        ))}
      </div>
      <Caption1>Saturación crítica (≥90%)</Caption1>
    </div>
  );
}

function estaVacio(g: GraficoDTO): boolean {
  if (g.tipo === "heatmap") return !g.matriz.some((fila) => fila.some((v) => v > 0));
  const total = g.series.reduce((s, serie) => s + serie.datos.reduce((a, b) => a + b, 0), 0);
  return total === 0;
}

function Cuerpo({ grafico, clase, alto }: { grafico: GraficoDTO; clase: string; alto: number }) {
  switch (grafico.tipo) {
    case "pastel":
    case "dona":
      return <Pastel g={grafico} clase={clase} dona={grafico.tipo === "dona"} />;
    case "lineas":
      return <Lineas g={grafico} clase={clase} />;
    case "area":
      return <Lineas g={grafico} clase={clase} area />;
    case "barras_h":
      return <BarrasH g={grafico} clase={clase} alto={alto} />;
    case "heatmap":
      return <Heatmap g={grafico} clase={clase} alto={alto} />;
    default:
      return <Barras g={grafico} clase={clase} apiladas={grafico.tipo === "barras_apiladas"} />;
  }
}

// ── Ejes y utilidades ───────────────────────────────────

function maxBonito(v: number): number {
  if (v <= 0) return 1;
  const exp = Math.floor(Math.log10(v));
  const base = 10 ** exp;
  for (const paso of [1, 2, 2.5, 5, 10]) {
    if (v <= paso * base) return paso * base;
  }
  return 10 * base;
}

/** Tope del eje: respeta `maximo` si el backend lo fijó (p. ej. 100 en porcentajes). */
function topeEje(g: GraficoDTO, valores: number[]): number {
  if (g.maximo && g.maximo > 0) return g.maximo;
  return maxBonito(Math.max(...valores, 1));
}

const COLOR_TEXTO = tokens.colorNeutralForeground2;
const COLOR_TENUE = tokens.colorNeutralForeground3;
const COLOR_REJILLA = tokens.colorNeutralStroke2;

function EjesY({
  max,
  x0,
  x1,
  y0,
  y1,
  formato,
}: {
  max: number;
  x0: number;
  x1: number;
  y0: number;
  y1: number;
  formato?: string;
}) {
  const pasos = 4;
  const lineas = [];
  for (let i = 0; i <= pasos; i++) {
    const y = y1 - ((y1 - y0) * i) / pasos;
    lineas.push(
      <g key={i}>
        <line x1={x0} y1={y} x2={x1} y2={y} stroke={COLOR_REJILLA} strokeWidth={1} />
        <text x={x0 - 8} y={y + 4} textAnchor="end" fontSize={12} fill={COLOR_TENUE}>
          {fmt((max * i) / pasos, formato)}
        </text>
      </g>,
    );
  }
  return <>{lineas}</>;
}

/** Línea horizontal punteada de referencia (aforo, meta, umbral). */
function LineaReferencia({
  valor,
  etiqueta,
  max,
  x0,
  x1,
  y0,
  y1,
}: {
  valor: number;
  etiqueta: string;
  max: number;
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}) {
  if (!valor || valor > max) return null;
  const y = y1 - ((y1 - y0) * valor) / max;
  return (
    <g>
      <line x1={x0} y1={y} x2={x1} y2={y} stroke="#E3001B" strokeWidth={1.5} strokeDasharray="7 5" opacity={0.85} />
      {etiqueta && (
        <text x={x1} y={y - 7} textAnchor="end" fontSize={11} fontWeight={600} fill="#E3001B">
          {etiqueta}
        </text>
      )}
    </g>
  );
}

function redondear(n: number): string {
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

function recortar(texto: string, max = 16): string {
  return texto.length > max ? `${texto.slice(0, max - 1)}…` : texto;
}

/** Parte una etiqueta en hasta 2 líneas según el ancho disponible, sin cortar palabras si se puede. */
function partirEtiqueta(texto: string, maxChars: number): string[] {
  if (texto.length <= maxChars) return [texto];
  const palabras = texto.split(" ");
  let l1 = "";
  let i = 0;
  while (i < palabras.length && (l1 ? `${l1} ${palabras[i]}` : palabras[i]).length <= maxChars) {
    l1 = l1 ? `${l1} ${palabras[i]}` : palabras[i];
    i++;
  }
  if (!l1) return [`${texto.slice(0, Math.max(maxChars - 1, 1))}…`];
  let l2 = palabras.slice(i).join(" ");
  if (l2.length > maxChars) l2 = `${l2.slice(0, Math.max(maxChars - 1, 1))}…`;
  return l2 ? [l1, l2] : [l1];
}

/** Etiqueta del eje X, centrada y en hasta 2 líneas según el ancho de su categoría. */
function EtiquetaX({ cx, y, texto, ancho }: { cx: number; y: number; texto: string; ancho: number }) {
  const maxChars = Math.max(6, Math.floor(ancho / 6.6));
  const lineas = partirEtiqueta(texto, maxChars);
  return (
    <text x={cx} y={y} textAnchor="middle" fontSize={12} fill={COLOR_TENUE}>
      {lineas.map((ln, i) => (
        <tspan key={i} x={cx} dy={i === 0 ? 0 : 13}>
          {ln}
        </tspan>
      ))}
    </text>
  );
}

// ── Barras (agrupadas o apiladas) ───────────────────────

function Barras({ g, clase, apiladas }: { g: GraficoDTO; clase: string; apiladas: boolean }) {
  const x0 = M.izq;
  const x1 = W - M.der;
  const y0 = M.arriba + 20;
  const y1 = H - M.abajo;
  const etiquetas = g.etiquetas.length ? g.etiquetas : [""];
  const series = g.series.length ? g.series : [{ nombre: "", datos: etiquetas.map(() => 0), color: null }];

  const max = topeEje(
    g,
    apiladas
      ? etiquetas.map((_, j) => series.reduce((s, serie) => s + (serie.datos[j] ?? 0), 0))
      : series.flatMap((s) => s.datos),
  );

  const n = etiquetas.length;
  const anchoGrupo = (x1 - x0) / n;
  const hueco = anchoGrupo * 0.22;
  const conLeyenda = series.filter((s) => s.nombre).length > 1;

  return (
    <>
      <EjesY max={max} x0={x0} x1={x1} y0={y0} y1={y1} formato={g.formato} />
      {etiquetas.map((etq, j) => {
        const baseX = x0 + anchoGrupo * j + hueco / 2;
        const anchoUtil = anchoGrupo - hueco;
        if (apiladas) {
          const anchoBarra = Math.min(anchoUtil, 90);
          const bx = baseX + (anchoUtil - anchoBarra) / 2;
          let acum = 0;
          return (
            <g key={j}>
              {series.map((s, k) => {
                const val = s.datos[j] ?? 0;
                const alto = ((y1 - y0) * val) / max;
                const y = y1 - acum - alto;
                acum += alto;
                return (
                  <rect key={k} className={clase} x={bx} y={y} width={anchoBarra} height={Math.max(alto, 0)} fill={colorSerie(k)}>
                    <title>{`${s.nombre}: ${fmt(val, g.formato)}`}</title>
                  </rect>
                );
              })}
              <EtiquetaX cx={baseX + anchoUtil / 2} y={y1 + 16} texto={etq} ancho={anchoGrupo} />
            </g>
          );
        }
        const m = series.length;
        const anchoBarra = Math.min(anchoUtil / m, 90);
        const offset = (anchoUtil - anchoBarra * m) / 2;
        return (
          <g key={j}>
            {series.map((s, k) => {
              const val = s.datos[j] ?? 0;
              const alto = ((y1 - y0) * val) / max;
              const bx = baseX + offset + anchoBarra * k;
              return (
                <g key={k}>
                  <rect
                    className={clase}
                    x={bx}
                    y={y1 - alto}
                    width={anchoBarra * 0.9}
                    height={Math.max(alto, 0)}
                    fill={s.color ?? colorSerie(k)}
                    rx={2}
                  >
                    <title>{`${s.nombre || etq}: ${fmt(val, g.formato)}`}</title>
                  </rect>
                  {m === 1 && val > 0 && (
                    <text x={bx + anchoBarra * 0.45} y={y1 - alto - 5} textAnchor="middle" fontSize={11} fill={COLOR_TENUE}>
                      {fmt(val, g.formato)}
                    </text>
                  )}
                </g>
              );
            })}
            <EtiquetaX cx={baseX + anchoUtil / 2} y={y1 + 16} texto={etq} ancho={anchoGrupo} />
          </g>
        );
      })}
      {g.referencia != null && (
        <LineaReferencia
          valor={g.referencia}
          etiqueta={g.etiqueta_referencia}
          max={max}
          x0={x0}
          x1={x1}
          y0={y0}
          y1={y1}
        />
      )}
      {conLeyenda && <Leyenda series={series} y={H - 24} />}
    </>
  );
}

function Leyenda({ series, y }: { series: GraficoDTO["series"]; y: number }) {
  let x = M.izq;
  return (
    <>
      {series.map((s, i) => {
        const nombre = recortar(s.nombre, 18);
        const el = (
          <g key={i}>
            <rect x={x} y={y} width={14} height={14} rx={2} fill={s.color ?? colorSerie(i)} />
            <text x={x + 20} y={y + 12} fontSize={12} fill={COLOR_TEXTO}>
              {nombre}
            </text>
          </g>
        );
        x += 20 + 8 * nombre.length + 24;
        return el;
      })}
    </>
  );
}

// ── Barras horizontales (ranking) ───────────────────────

function BarrasH({ g, clase, alto }: { g: GraficoDTO; clase: string; alto: number }) {
  const etiquetas = g.etiquetas.length ? g.etiquetas : [""];
  const datos = g.series[0]?.datos ?? [];
  const col = g.series[0]?.color ?? colorSerie(0);
  const total = datos.reduce((a, b) => a + b, 0) || 1;
  const max = topeEje(g, datos);

  const anchoEtiqueta = 104;
  const x0 = M.izq + anchoEtiqueta - 40;
  const x1 = W - M.der - 86; // deja sitio al valor a la derecha
  const y0 = M.arriba + 10;
  const y1 = alto - 34;
  const n = etiquetas.length;
  const paso = (y1 - y0) / Math.max(n, 1);
  const altoBarra = Math.min(paso * 0.62, 26);

  return (
    <>
      {etiquetas.map((etq, i) => {
        const val = datos[i] ?? 0;
        const y = y0 + paso * i + (paso - altoBarra) / 2;
        const ancho = Math.max(((x1 - x0) * val) / max, val > 0 ? 2 : 0);
        const pct = Math.round((100 * val) / total);
        return (
          <g key={i}>
            <text x={x0 - 10} y={y + altoBarra / 2 + 4} textAnchor="end" fontSize={12.5} fill={COLOR_TEXTO}>
              {recortar(etq, 14)}
            </text>
            <rect x={x0} y={y} width={x1 - x0} height={altoBarra} rx={3} fill={COLOR_REJILLA} opacity={0.45} />
            <rect className={clase} x={x0} y={y} width={ancho} height={altoBarra} rx={3} fill={col}>
              <title>{`${etq}: ${fmt(val, g.formato)}`}</title>
            </rect>
            <text
              x={x1 + 10}
              y={y + altoBarra / 2 + 4}
              fontSize={12.5}
              fontWeight={600}
              fill={COLOR_TEXTO}
              fontFamily={fuentes.titulos}
            >
              {fmt(val, g.formato)}
            </text>
            {g.formato !== "porcentaje" && (
              <text x={x1 + 62} y={y + altoBarra / 2 + 4} fontSize={11} fill={COLOR_TENUE}>
                {`${pct}%`}
              </text>
            )}
          </g>
        );
      })}
      {g.referencia != null && g.referencia <= max && (
        <g>
          <line
            x1={x0 + ((x1 - x0) * g.referencia) / max}
            y1={y0 - 4}
            x2={x0 + ((x1 - x0) * g.referencia) / max}
            y2={y1}
            stroke="#E3001B"
            strokeWidth={1.5}
            strokeDasharray="7 5"
            opacity={0.85}
          />
          {g.etiqueta_referencia && (
            <text
              x={x0 + ((x1 - x0) * g.referencia) / max}
              y={y1 + 18}
              textAnchor="middle"
              fontSize={11}
              fontWeight={600}
              fill="#E3001B"
            >
              {g.etiqueta_referencia}
            </text>
          )}
        </g>
      )}
    </>
  );
}

// ── Líneas y área ───────────────────────────────────────

function Lineas({ g, clase, area = false }: { g: GraficoDTO; clase: string; area?: boolean }) {
  const x0 = M.izq;
  const x1 = W - M.der;
  const y0 = M.arriba + 20;
  const y1 = H - M.abajo;
  const etiquetas = g.etiquetas.length ? g.etiquetas : [""];
  const n = etiquetas.length;
  const max = topeEje(g, g.series.flatMap((s) => s.datos));
  const paso = n > 1 ? (x1 - x0) / (n - 1) : 0;
  const px = (j: number) => x0 + paso * j;
  const py = (v: number) => y1 - ((y1 - y0) * v) / max;
  const conLeyenda = g.series.filter((s) => s.nombre).length > 1;
  const idDeg = `deg-${g.titulo.replace(/\W/g, "").slice(0, 14)}`;

  return (
    <>
      <EjesY max={max} x0={x0} x1={x1} y0={y0} y1={y1} formato={g.formato} />
      {area && (
        <defs>
          <linearGradient id={idDeg} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={g.series[0]?.color ?? colorSerie(0)} stopOpacity={0.34} />
            <stop offset="100%" stopColor={g.series[0]?.color ?? colorSerie(0)} stopOpacity={0.02} />
          </linearGradient>
        </defs>
      )}
      {g.series.map((s, k) => {
        const valores = s.datos.slice(0, n);
        const puntos = valores.map((v, j) => `${px(j)},${py(v)}`).join(" ");
        const col = s.color ?? colorSerie(k);
        return (
          <g key={k}>
            {area && k === 0 && valores.length > 1 && (
              <polygon points={`${px(0)},${y1} ${puntos} ${px(valores.length - 1)},${y1}`} fill={`url(#${idDeg})`} />
            )}
            <polyline
              points={puntos}
              fill="none"
              stroke={col}
              strokeWidth={area ? 2.5 : 3}
              strokeLinejoin="round"
              strokeLinecap="round"
            />
            {valores.map((v, j) => (
              <circle
                key={j}
                className={clase}
                cx={px(j)}
                cy={py(v)}
                r={area ? 3.5 : 4}
                fill={col}
                stroke={tokens.colorNeutralBackground1}
                strokeWidth={1.5}
              >
                <title>{`${etiquetas[j]} · ${s.nombre || ""}: ${fmt(v, g.formato)}`}</title>
              </circle>
            ))}
          </g>
        );
      })}
      {g.referencia != null && (
        <LineaReferencia
          valor={g.referencia}
          etiqueta={g.etiqueta_referencia}
          max={max}
          x0={x0}
          x1={x1}
          y0={y0}
          y1={y1}
        />
      )}
      {etiquetas.map((etq, j) =>
        j % Math.ceil(n / 10) === 0 ? (
          <EtiquetaX key={j} cx={px(j)} y={y1 + 16} texto={etq} ancho={Math.max(paso, 54)} />
        ) : null,
      )}
      {conLeyenda && <Leyenda series={g.series} y={H - 24} />}
    </>
  );
}

// ── Pastel / Dona ───────────────────────────────────────

function Pastel({ g, clase, dona }: { g: GraficoDTO; clase: string; dona: boolean }) {
  const datos = g.series[0]?.datos ?? [];
  const total = datos.reduce((a, b) => a + b, 0) || 1;
  const cx = W * 0.3;
  const cy = H * 0.52;
  const r = Math.min(W * 0.19, H * 0.35);
  let ang = -Math.PI / 2;

  const polar = (radio: number, a: number) => ({ x: cx + radio * Math.cos(a), y: cy + radio * Math.sin(a) });
  const visibles = datos.map((v, i) => ({ v, i })).filter((d) => d.v > 0);

  return (
    <>
      {datos.map((val, i) => {
        const barrido = (2 * Math.PI * val) / total;
        const a0 = ang;
        const a1 = ang + barrido;
        ang = a1;
        if (val === 0) return null;
        const p0 = polar(r, a0);
        const p1 = polar(r, a1);
        const grande = barrido > Math.PI ? 1 : 0;
        const d = `M ${cx} ${cy} L ${p0.x} ${p0.y} A ${r} ${r} 0 ${grande} 1 ${p1.x} ${p1.y} Z`;
        return (
          <path key={i} className={clase} d={d} fill={colorSerie(i)} stroke={tokens.colorNeutralBackground1} strokeWidth={2}>
            <title>{`${g.etiquetas[i] ?? ""}: ${fmt(val, g.formato)} (${Math.round((100 * val) / total)}%)`}</title>
          </path>
        );
      })}
      {dona && (
        <>
          <circle cx={cx} cy={cy} r={r * 0.58} fill={tokens.colorNeutralBackground1} />
          <text
            x={cx}
            y={cy + 2}
            textAnchor="middle"
            fontSize={30}
            fontWeight={600}
            fill={COLOR_TEXTO}
            fontFamily={fuentes.titulos}
          >
            {redondear(total)}
          </text>
          <text x={cx} y={cy + 22} textAnchor="middle" fontSize={11} fill={COLOR_TENUE}>
            {g.formato === "horas" ? "horas" : "total"}
          </text>
        </>
      )}
      {visibles.slice(0, 10).map(({ v: val, i }, pos) => {
        const y = Math.max(H * 0.16, H * 0.5 - visibles.length * 13) + pos * 26;
        return (
          <g key={i}>
            <rect x={W * 0.58} y={y} width={12} height={12} rx={2} fill={colorSerie(i)} />
            <text x={W * 0.58 + 19} y={y + 11} fontSize={12.5} fill={COLOR_TEXTO}>
              {recortar(g.etiquetas[i] ?? "", 18)}
            </text>
            <text
              x={W - M.der}
              y={y + 11}
              textAnchor="end"
              fontSize={12.5}
              fontWeight={600}
              fill={COLOR_TEXTO}
              fontFamily={fuentes.titulos}
            >
              {`${fmt(val, g.formato)} · ${Math.round((100 * val) / total)}%`}
            </text>
          </g>
        );
      })}
    </>
  );
}

// ── Mapa de calor ───────────────────────────────────────

function Heatmap({ g, clase, alto }: { g: GraficoDTO; clase: string; alto: number }) {
  const filas = g.filas;
  const columnas = g.columnas;
  const semaforo = g.escala === "semaforo";
  const izq = M.izq + 10;
  const arriba = 44;
  const x1 = W - M.der;
  const y1 = alto - 30;
  const cw = (x1 - izq) / Math.max(columnas.length, 1);
  const ch = (y1 - arriba) / Math.max(filas.length, 1);
  const max = g.maximo && g.maximo > 0 ? g.maximo : Math.max(...g.matriz.flat(), 1);

  return (
    <>
      {columnas.map((col, ci) => (
        <text
          key={`c${ci}`}
          x={izq + cw * ci + cw / 2}
          y={arriba - 10}
          textAnchor="middle"
          fontSize={11}
          fill={COLOR_TENUE}
        >
          {recortar(String(col), 6)}
        </text>
      ))}
      {filas.map((fila, fi) => (
        <g key={fi}>
          <text x={izq - 10} y={arriba + ch * fi + ch / 2 + 4} textAnchor="end" fontSize={12.5} fill={COLOR_TEXTO}>
            {recortar(String(fila), 8)}
          </text>
          {columnas.map((_, ci) => {
            const val = g.matriz[fi]?.[ci] ?? 0;
            const intensidad = max > 0 ? val / max : 0;
            const paso = semaforo ? tonoSemaforo(val) : null;
            const relleno = val
              ? (paso?.fondo ?? "#0969c3")
              : tokens.colorNeutralBackground3;
            const opacidad = val && !semaforo ? 0.18 + intensidad * 0.82 : 1;
            const colorTexto = semaforo
              ? (paso?.texto ?? COLOR_TEXTO)
              : intensidad > 0.5
                ? "#ffffff"
                : COLOR_TEXTO;
            return (
              <g key={ci}>
                <rect
                  className={clase}
                  x={izq + cw * ci + 1.5}
                  y={arriba + ch * fi + 1.5}
                  width={cw - 3}
                  height={ch - 3}
                  rx={3}
                  fill={relleno}
                  fillOpacity={opacidad}
                >
                  <title>{`${fila} · ${columnas[ci]}: ${fmt(val, g.formato)}`}</title>
                </rect>
                {val > 0 && ch > 20 && (
                  <text
                    x={izq + cw * ci + cw / 2}
                    y={arriba + ch * fi + ch / 2 + 4}
                    textAnchor="middle"
                    fontSize={cw < 40 ? 9.5 : 11}
                    fill={colorTexto}
                    fontWeight={500}
                  >
                    {g.formato === "porcentaje" ? `${Math.round(val)}%` : redondear(val)}
                  </text>
                )}
              </g>
            );
          })}
        </g>
      ))}
    </>
  );
}
