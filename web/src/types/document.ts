export type DocumentType =
  | "rg"
  | "cpf"
  | "income_proof"
  | "address_proof"
  | "fgts_statement"
  | "bank_statement"
  | "marriage_cert"
  | "other";

export type DocumentStatus =
  | "pending"
  | "uploaded"
  | "processing"
  | "validated"
  | "rejected";

export type OcrStatus = "pending" | "processing" | "done" | "failed" | "skipped";

export interface DocumentResponse {
  id: number;
  lead_id: number;
  proposal_id?: number;
  type: DocumentType;
  file_name?: string;
  file_size_kb?: number;
  file_hash?: string;
  mime_type?: string;
  status: DocumentStatus;
  ocr_status?: OcrStatus;
  ocr_data?: Record<string, unknown>;
  ocr_confidence?: number;
  rejection_reason?: string;
  uploaded_by_lead: boolean;
  validated_by?: number;
  validated_at?: string;
  created_at: string;
  read_url?: string;
}

export interface ChecklistResponse {
  proposal_id: number;
  documents: DocumentResponse[];
  total: number;
  validated: number;
  pending: number;
  rejected: number;
  is_complete: boolean;
}

export const DOCUMENT_TYPE_LABELS: Record<DocumentType, string> = {
  rg: "RG / CNH",
  cpf: "CPF",
  income_proof: "Comprovante de Renda",
  address_proof: "Comprovante de Residência",
  fgts_statement: "Extrato FGTS",
  bank_statement: "Extrato Bancário",
  marriage_cert: "Certidão de Casamento",
  other: "Outro Documento",
};

export const CHECKLIST_BY_FINANCING: Record<string, DocumentType[]> = {
  cash: ["rg", "cpf", "income_proof"],
  fgts: ["rg", "cpf", "income_proof", "fgts_statement", "address_proof"],
  bank: ["rg", "cpf", "income_proof", "address_proof", "bank_statement"],
  default: ["rg", "cpf", "income_proof", "address_proof"],
};
