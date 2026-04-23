export type ERPType = "sienge" | "omie" | "sap" | "generic";

export interface TenantERPConfigDTO {
  id: number;
  tenant_id: number;
  erp_type: ERPType | string;
  name: string;
  webhook_url: string | null;
  api_base_url: string | null;
  is_active: boolean;
  sync_on_sale: boolean;
  sync_on_cancel: boolean;
  erp_config: Record<string, unknown> | null;
  api_key: string | null;
  webhook_secret: string | null;
  inbound_secret: string | null;
  created_at: string;
  updated_at: string;
}

export interface ERPTestResult {
  success: boolean;
  status_code?: number;
  error?: string;
}

export interface ERPSyncLogDTO {
  id: number;
  tenant_id: number;
  erp_config_id: number;
  customer_id: number | null;
  contract_id: number | null;
  event_type: string;
  status: string;
  attempt_number: number;
  payload_sent: Record<string, unknown> | null;
  response_status: number | null;
  response_body: string | null;
  error_message: string | null;
  duration_ms: number | null;
  created_at: string;
}
