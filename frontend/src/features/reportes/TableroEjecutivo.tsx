/**
 * Tablero Ejecutivo: la portada del módulo.
 *
 * Cruza horarios, reservas, soporte, inventario, marcaciones y bitácora para
 * responder de un vistazo cómo viene funcionando el parque de laboratorios, y
 * compara cada indicador contra el periodo anterior del mismo largo.
 */
import {
  Button,
  Caption1,
  Dropdown,
  Field,
  Input,
  Option,
  Spinner,
  makeStyles,
  tokens,
} from "@fluentui/react-components";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { EstadoError } from "../../components/feedback/Estados";
import { BarraFiltros } from "../../components/layout/EncabezadoPagina";
import {
  type Filtros,
  type Formato,
  type OpcionesFiltro,
  cargarTablero,
  exportarTablero,
} from "./api";
import { MenuExportar } from "./MenuExportar";
import { ResultadoReporte } from "./ResultadoReporte";

const useEstilos = makeStyles({
  raiz: { display: "flex", flexDirection: "column", gap: "18px" },
  carga: { display: "flex", justifyContent: "center", padding: "64px" },
  barraSuperior: {
    display: "flex",
    alignItems: "flex-end",
    justifyContent: "space-between",
    gap: "16px",
    flexWrap: "wrap",
  },
  acciones: { display: "flex", alignItems: "center", gap: "8px" },
  pie: {
    color: tokens.colorNeutralForeground3,
    borderTop: `1px solid ${tokens.colorNeutralStroke2}`,
    paddingTop: "10px",
  },
});

/** Fecha de hoy (o con un desplazamiento en días) como YYYY-MM-DD. */
function fechaISO(diasAtras = 0): string {
  const d = new Date();
  d.setDate(d.getDate() - diasAtras);
  return d.toISOString().slice(0, 10);
}

const RANGOS = [
  { valor: "7", etiqueta: "Últimos 7 días" },
  { valor: "30", etiqueta: "Últimos 30 días" },
  { valor: "90", etiqueta: "Últimos 90 días" },
  { valor: "180", etiqueta: "Último semestre" },
];

export function TableroEjecutivo({ opciones }: { opciones: OpcionesFiltro }) {
  const estilos = useEstilos();
  const [desde, setDesde] = useState(() => fechaISO(29));
  const [hasta, setHasta] = useState(() => fechaISO(0));
  const [laboratorio, setLaboratorio] = useState("");

  const filtros: Filtros = { desde, hasta };
  if (laboratorio) filtros.laboratorio = laboratorio;

  const consulta = useQuery({
    queryKey: ["reportes", "tablero", desde, hasta, laboratorio],
    queryFn: () => cargarTablero(filtros),
  });

  const aplicarRango = (dias: string) => {
    setDesde(fechaISO(Number(dias) - 1));
    setHasta(fechaISO(0));
  };

  const limpiar = () => {
    setDesde(fechaISO(29));
    setHasta(fechaISO(0));
    setLaboratorio("");
  };

  const nombreLab =
    opciones.laboratorios.find((l) => String(l.id) === laboratorio)?.nombre ?? "Todos los laboratorios";
  const diasRango = Math.max(
    1,
    Math.round((new Date(hasta).getTime() - new Date(desde).getTime()) / 86_400_000) + 1,
  );
  const rangoActual = RANGOS.find((r) => Number(r.valor) === diasRango)?.valor ?? "";

  return (
    <div className={estilos.raiz}>
      <div className={estilos.barraSuperior}>
        <BarraFiltros>
          <Field label="Desde">
            <Input type="date" value={desde} onChange={(_, d) => setDesde(d.value)} />
          </Field>
          <Field label="Hasta">
            <Input type="date" value={hasta} onChange={(_, d) => setHasta(d.value)} />
          </Field>
          <Field label="Periodo rápido">
            <Dropdown
              placeholder="Elegir"
              value={RANGOS.find((r) => r.valor === rangoActual)?.etiqueta ?? "Personalizado"}
              selectedOptions={rangoActual ? [rangoActual] : []}
              onOptionSelect={(_, d) => d.optionValue && aplicarRango(d.optionValue)}
            >
              {RANGOS.map((r) => (
                <Option key={r.valor} value={r.valor}>
                  {r.etiqueta}
                </Option>
              ))}
            </Dropdown>
          </Field>
          <Field label="Laboratorio">
            <Dropdown
              value={nombreLab}
              selectedOptions={[laboratorio]}
              onOptionSelect={(_, d) => setLaboratorio(d.optionValue ?? "")}
            >
              <Option value="">Todos los laboratorios</Option>
              {opciones.laboratorios.map((l) => (
                <Option key={l.id} value={String(l.id)}>
                  {l.nombre}
                </Option>
              ))}
            </Dropdown>
          </Field>
        </BarraFiltros>

        <div className={estilos.acciones}>
          <Button appearance="subtle" onClick={limpiar}>
            Limpiar
          </Button>
          <MenuExportar
            disabled={consulta.isLoading || consulta.isError}
            onExportar={(formato: Formato) => exportarTablero(formato, filtros)}
          />
        </div>
      </div>

      {consulta.isLoading ? (
        <div className={estilos.carga}>
          <Spinner label="Calculando indicadores…" />
        </div>
      ) : consulta.isError ? (
        <EstadoError error={consulta.error} onReintentar={() => void consulta.refetch()} />
      ) : consulta.data ? (
        <>
          <ResultadoReporte datos={consulta.data} />
          <Caption1 className={estilos.pie}>
            {`Periodo analizado: ${consulta.data.rango.desde} a ${consulta.data.rango.hasta} · ${nombreLab} · `}
            {"Cada indicador se compara contra el periodo anterior del mismo largo."}
          </Caption1>
        </>
      ) : null}
    </div>
  );
}
