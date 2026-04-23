/** Tipos da API /financing */

export interface FinancingProcessDto {
  id: number;
  tenant_id: number;
  customer_id: number;
  modality: string;
  status: string;
  bank_name: string | null;
  bank_process_id: string | null;
  requested_value: string | null;
  approved_value: string | null;
  interest_rate: string | null;
  term_months: number | null;
  fgts_balance: string | null;
  fgts_queried_at: string | null;
  bank_notes: string | null;
  responsible_id: number | null;
  submitted_to_bank_at: string | null;
  bank_approved_at: string | null;
  credit_released_at: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface FinancingDocumentDto {
  id: number;
  process_id: number;
  doc_type: string;
  label: string;
  is_required: boolean;
  status: string;
  s3_key: string | null;
  rejection_reason: string | null;
  validated_at: string | null;
  validated_by: number | null;
  created_at: string | null;
}

export interface FinancingTimelineDto {
  id: number;
  process_id: number;
  event_type: string;
  description: string;
  created_by: number | null;
  event_metadata: Record<string, unknown> | null;
  created_at: string | null;
}

export interface FinancingUploadLink {
  doc_id: number;
  doc_type: string;
  label: string;
  status: string;
  upload_url: string;
  rejection_reason: string | null;
}

export interface FinancingDetailResponse {
  process: FinancingProcessDto;
  documents: FinancingDocumentDto[];
  timeline: FinancingTimelineDto[];
  upload_links?: FinancingUploadLink[] | null;
}

export interface FinancingSummaryResponse {
  total: number;
  by_status: Record<string, number>;
  approval_rate: number;
  release_rate: number;
  pending_docs: number;
  under_analysis: number;
}

export interface FinancingAttentionRow {
  process_id: number;
  customer_id: number;
  lead_name: string;
  status: string;
  updated_at: string | null;
}

