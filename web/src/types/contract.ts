export type ContractStatus =
  | "draft"
  | "sent_for_signature"
  | "partially_signed"
  | "fully_signed"
  | "cancelled";

export interface Signatory {
  name: string;
  email: string;
  role: string;
  signed_at?: string;
  clicksign_key?: string;
}

export interface Contract {
  id: number;
  proposal_id: number;
  lead_id: number;
  unit_id: number;
  status: ContractStatus;
  pdf_hash?: string;
  signatories: Signatory[];
  clicksign_envelope_id?: string;
  sent_for_signature_at?: string;
  fully_signed_at?: string;
  cancelled_at?: string;
  cancellation_reason?: string;
  credit_risk_override: boolean;
  created_at: string;
  read_url?: string;
  erp_webhook_status?: string;
}

export const CONTRACT_STATUS_LABELS: Record<ContractStatus, string> = {
  draft: "Rascunho",
  sent_for_signature: "Aguardando Assinaturas",
  partially_signed: "Parcialmente Assinado",
  fully_signed: "Contrato Assinado",
  cancelled: "Cancelado",
};
