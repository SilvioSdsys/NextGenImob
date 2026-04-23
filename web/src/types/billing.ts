export type SubscriptionStatus =
  | "active"
  | "past_due"
  | "grace_period"
  | "suspended"
  | "cancelled";

export type CreditType = "whatsapp" | "serasa" | "signature" | "ocr" | "ai";

/** Resposta de GET /billing/tenant-billing-status — qualquer usuário autenticado. */
export interface TenantBillingStatusResponse {
  status: SubscriptionStatus;
  grace_period_end: string | null;
  show_payment_banner: boolean;
}

export interface BillingSubscriptionResponse {
  status: SubscriptionStatus;
  plan_name: string;
  price_monthly_brl: number;
  current_period_start: string;
  current_period_end: string;
  grace_period_end: string | null;
  cancel_at_period_end: boolean;
  leads_used_current_month: number;
  leads_limit: number; // -1 = ilimitado
  features_enabled: string[];
  /** Presente na API backend (schema BillingSubscriptionResponse). */
  show_payment_banner?: boolean;
}

export interface CreditBalanceResponse {
  whatsapp_credits: number;
  serasa_credits: number;
  signature_credits: number;
  ocr_credits: number;
  ai_credits: number;
}

export interface CreditTransaction {
  id: number;
  credit_type: CreditType;
  amount: number;
  balance_after: number;
  description: string | null;
  created_at: string;
}

export interface Invoice {
  id: string;
  amount_brl: number;
  status: "paid" | "open" | "void";
  due_date: string;
  paid_at: string | null;
  invoice_url: string | null;
  mock?: boolean;
}

export interface SuperAdminTenant {
  id: number;
  name: string;
  status: SubscriptionStatus;
  plan_name: string;
  price_monthly_brl: number;
  leads_used_current_month: number;
  max_leads_per_month: number;
  current_period_end: string;
  grace_period_end: string | null;
  created_at: string;
}

export interface GlobalMetrics {
  mrr_brl: number;
  tenants_total: number;
  tenants_active: number;
  tenants_past_due: number;
  tenants_grace_period: number;
  tenants_suspended: number;
  tenants_new_30d: number;
  tenants_churned_30d: number;
  churn_rate_30d: number;
  leads_total_month: number;
  plan_distribution: Record<string, number>;
}

export interface TenantOverrideRequest {
  action: "extend_grace_period" | "add_credits" | "change_plan" | "reactivate";
  params: Record<string, unknown>;
  reason: string;
}
