export interface BalloonItem {
  date: string;
  value: number;
}

export type ProposalStatus =
  | "draft"
  | "pending_approval"
  | "approved"
  | "rejected"
  | "cancelled"
  | "won";

export interface Proposal {
  id: number;
  lead_id: number;
  lead_name?: string | null;
  broker_name?: string | null;
  unit_id: number;
  broker_id: number;
  entry_value: number;
  entry_percent: number;
  monthly_installments: number;
  monthly_value: number;
  balloon_schedule: BalloonItem[];
  keys_value?: number;
  total_value: number;
  discount_value: number;
  discount_percent: number;
  status: ProposalStatus;
  approved_by?: number;
  approved_at?: string;
  rejection_reason?: string;
  numero_proposta?: string | null;
  observacoes?: string | null;
  validade_proposta?: string | null;
  forma_pagamento?: string | null;
  banco_financiamento?: string | null;
  aprovado_por?: number | null;
  aprovado_em?: string | null;
  rejeitado_por?: number | null;
  rejeitado_em?: string | null;
  motivo_rejeicao?: string | null;
  pdf_url?: string;
  notes?: string;
  created_at: string;
  unit_number?: string;
  development_name?: string;
}

export interface PaginatedProposals {
  items: Proposal[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ProposalFormValues {
  entry_percent: number;
  monthly_installments: number;
  balloon_schedule: BalloonItem[];
  keys_value: number;
  discount_percent: number;
  notes: string;
}

export interface ValidationError {
  error: string;
  field?: string;
  min_percent?: number;
  min_value?: number;
  received_percent?: number;
  min_total?: number;
  expected?: number;
  computed?: number;
  message?: string;
}

export const PROPOSAL_STATUS_LABELS: Record<ProposalStatus, string> = {
  draft: "Rascunho",
  pending_approval: "Aguardando Aprovação",
  approved: "Aprovada",
  rejected: "Rejeitada",
  cancelled: "Cancelada",
  won: "Venda Concluída",
};

export const PROPOSAL_STATUS_COLORS: Record<ProposalStatus, string> = {
  draft: "#6B7280",
  pending_approval: "#F59E0B",
  approved: "#22C55E",
  rejected: "#EF4444",
  cancelled: "#9CA3AF",
  won: "#8B5CF6",
};
