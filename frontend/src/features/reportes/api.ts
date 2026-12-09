/**
 * Módulo de Reportes / BI (solo Admin). Llamadas a la API y tipos.
 * El backend arma los datos y los gráficos; aquí solo se piden y se descargan.
 */
import { api } from "../../api/client";
import { ENDPOINTS } from "../../api/endpoints";

export type Formato = "xlsx" | "csv" | "pdf" | "docx";

export const FORMATOS: { valor: Formato; etiqueta: string }[] = [
  { valor: "pdf", etiqueta: "PDF" },
  { valor: "xlsx", etiqueta: "Excel" },
  { valor: "csv", etiqueta: "CSV" },
  { valor: "docx", etiqueta: "Word" },
];

export type TipoGrafico =
  | "barras"
  | "barras_apiladas"
  | "barras_h"
  | "lineas"
  | "area"
  | "pastel"
  | "dona"
  | "heatmap";
export type TipoColumna = "texto" | "numero" | "porcentaje" | "fecha" | "duracion";
export type FormatoValor = "numero" | "porcentaje" | "horas" | "minutos";
export type Tono = "exito" | "aviso" | "peligro" | "info" | "marca" | "neutro";

export interface SerieDTO {
  nombre: string;
  datos: number[];
  color: string | null;
}

export interface GraficoDTO {
  tipo: TipoGrafico;
  titulo: string;
  etiquetas: string[];
  series: SerieDTO[];
  filas: string[];
  columnas: string[];
  matriz: number[][];
  ancho: number;
  /** Extras del tablero ejecutivo (opcionales en reportes antiguos). */
  subtitulo?: string;
  formato?: FormatoValor;
  referencia?: number | null;
  etiqueta_referencia?: string;
  maximo?: number | null;
  escala?: "azul" | "semaforo";
  detalles?: string[];
}

export interface KpiDTO {
  etiqueta: string;
  valor: string;
  tono: Tono;
  ayuda: string;
  /** Extras del tablero ejecutivo (opcionales en reportes antiguos). */
  unidad?: string;
  detalle?: string;
  contexto?: string;
  tendencia?: number | null;
  tendencia_etiqueta?: string;
  subir_es_bueno?: boolean;
  progreso?: number | null;
  icono?: string;
  insignia?: string;
}

export interface ColumnaDTO {
  clave: string;
  titulo: string;
  tipo: TipoColumna;
  ancho: number;
}

export type Celda = string | number | boolean | null;

export interface DatosReporte {
  kpis: KpiDTO[];
  graficos: GraficoDTO[];
  columnas: ColumnaDTO[];
  filas: Celda[][];
  total: number;
  reporte?: { id: string; nombre: string; descripcion: string };
}

export interface ReporteMeta {
  id: string;
  nombre: string;
  grupo: string;
  descripcion: string;
  filtros: string[];
  icono: string;
}

export interface GrupoReporte {
  clave: string;
  titulo: string;
  reportes: ReporteMeta[];
}

export interface OpcionLab {
  id: number;
  nombre: string;
}
export interface OpcionPeriodo {
  id: number;
  nombre: string;
  vigente: boolean;
}
export interface OpcionesFiltro {
  laboratorios: OpcionLab[];
  periodos: OpcionPeriodo[];
}

export interface Catalogo {
  grupos: GrupoReporte[];
  filtros: OpcionesFiltro;
}

export interface EntidadPivote {
  id: string;
  label: string;
  filtros: string[];
  dimensiones: { id: string; label: string }[];
  medidas: { id: string; label: string }[];
}

export interface PivoteMeta {
  entidades: EntidadPivote[];
  filtros: OpcionesFiltro;
}

export interface CuerpoPivote {
  entidad: string;
  filas: string;
  columnas?: string | null;
  medida: string;
  desde?: string;
  hasta?: string;
  laboratorio?: number | null;
}

/** Parámetros de filtro que se mandan como query string (solo los que tienen valor). */
export type Filtros = Record<string, string>;

export async function cargarCatalogo(): Promise<Catalogo> {
  const { data } = await api.get<Catalogo>(ENDPOINTS.reportes.catalogo);
  return data;
}

export async function cargarDashboard(): Promise<DatosReporte> {
  const { data } = await api.get<DatosReporte>(ENDPOINTS.reportes.dashboard);
  return data;
}

/** Tablero ejecutivo: KPI comparados contra el periodo anterior. */
export interface DatosTablero extends DatosReporte {
  rango: { desde: string; hasta: string };
}

export async function cargarTablero(filtros: Filtros): Promise<DatosTablero> {
  const { data } = await api.get<DatosTablero>(ENDPOINTS.reportes.tablero, { params: filtros });
  return data;
}

export async function exportarTablero(formato: Formato, filtros: Filtros): Promise<void> {
  const respuesta = await api.get<Blob>(ENDPOINTS.reportes.tableroExportar, {
    params: { formato, ...filtros },
    responseType: "blob",
  });
  descargar(respuesta.data, respuesta.headers["content-disposition"], `resumen-ejecutivo.${formato}`);
}

export async function cargarReporte(id: string, filtros: Filtros): Promise<DatosReporte> {
  const { data } = await api.get<DatosReporte>(ENDPOINTS.reportes.datos(id), { params: filtros });
  return data;
}

export async function cargarPivoteMeta(): Promise<PivoteMeta> {
  const { data } = await api.get<PivoteMeta>(ENDPOINTS.reportes.pivoteMeta);
  return data;
}

export async function construirPivote(cuerpo: CuerpoPivote): Promise<DatosReporte> {
  const { data } = await api.post<DatosReporte>(ENDPOINTS.reportes.pivote, cuerpo);
  return data;
}

export async function exportarReporte(id: string, formato: Formato, filtros: Filtros): Promise<void> {
  const respuesta = await api.get<Blob>(ENDPOINTS.reportes.exportar(id), {
    params: { formato, ...filtros },
    responseType: "blob",
  });
  descargar(respuesta.data, respuesta.headers["content-disposition"], `${id}.${formato}`);
}

export async function exportarPivote(cuerpo: CuerpoPivote, formato: Formato): Promise<void> {
  const respuesta = await api.post<Blob>(ENDPOINTS.reportes.pivoteExportar, cuerpo, {
    params: { formato },
    responseType: "blob",
  });
  descargar(respuesta.data, respuesta.headers["content-disposition"], `reporte-dinamico.${formato}`);
}

/** Dispara la descarga del archivo en el navegador. */
function descargar(blob: Blob, contentDisposition: unknown, porDefecto: string): void {
  const cabecera = String(contentDisposition ?? "");
  const nombre = /filename="([^"]+)"/.exec(cabecera)?.[1] ?? porDefecto;
  const url = URL.createObjectURL(blob);
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  document.body.appendChild(enlace);
  enlace.click();
  enlace.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
