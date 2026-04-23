export type CreditRiskLabel = "low" | "medium" | "high" | "very_high";

export interface CreditCheck {
  id: number;
  proposal_id: number;
  score?: number;
  risk_label?: CreditRiskLabel;
  status: string;
  credits_consumed: number;
  consulted_at?: string;
}

export const CREDIT_RISK_LABELS: Record<CreditRiskLabel, string> = {
  low: "Baixo",
  medium: "Médio",
  high: "Alto",
  very_high: "Muito Alto",
};

export const CREDIT_RISK_COLORS: Record<CreditRiskLabel, string> = {
  low: "bg-green-100 text-green-800",
  medium: "bg-yellow-100 text-yellow-800",
  high: "bg-red-100 text-red-700",
  very_high: "bg-red-200 text-red-900",
};
