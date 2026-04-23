export type VisitScheduleStatus = "agendada" | "confirmada" | "realizada" | "cancelada" | "nao_compareceu" | "remarcada";

export type VisitScheduleLocalTipo =
  | "empreendimento"
  | "apartamento_modelo"
  | "terreno"
  | "escritorio"
  | "outro";

export interface VisitSchedule {
  id: number;
  lead_id: number;
  lead_name?: string | null;
  broker_id: number;
  data_visita: string; // YYYY-MM-DD
  hora_inicio: string; // HH:MM:SS
  hora_fim?: string | null;
  local_tipo: VisitScheduleLocalTipo | string;
  local_endereco?: string | null;
  development_id?: number | null;
  unit_id?: number | null;
  observacoes?: string | null;
  status: VisitScheduleStatus | string;
  created_at: string;
}

