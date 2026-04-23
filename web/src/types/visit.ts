export type VisitStatus = "agendada" | "realizada" | "cancelada" | "remarcada";
export type VisitTipoLocal = "stand" | "apartamento_modelo" | "terreno" | "online";

export interface Visit {
  id: number;
  lead_id: number;
  owner_id: number;
  development_id: number | null;
  data_visita: string;
  local: string | null;
  tipo_local: VisitTipoLocal | null;
  observacoes: string | null;
  status: VisitStatus;
  created_at: string;
  updated_at: string;
}
