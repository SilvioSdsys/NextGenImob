export type LeadStage =
  | "new"
  | "contacted"
  | "qualified"
  | "visit_scheduled"
  | "proposal"
  | "negotiating"
  | "won"
  | "lost";

export type LeadSource =
  | "facebook"
  | "instagram"
  | "vivareal"
  | "zapimoveis"
  | "olx"
  | "site"
  | "whatsapp"
  | "manual"
  | "indicacao"
  | "outro";

export type ScoreLabel = "cold" | "warm" | "hot";

export interface Lead {
  id: number;
  name: string;
  email_masked: string | null;
  phone_masked: string | null;
  source: LeadSource;
  stage: LeadStage;
  owner_id: number | null;
  development_id: number | null;
  score: number | null;
  score_label: ScoreLabel | null;
  tags: string[];
  fgts: boolean;
  investor: boolean;
  last_contact_at: string | null;
  created_at: string;
}

export interface LeadDetail extends Lead {
  notes: string | null;
  utm_source: string | null;
  utm_medium: string | null;
  utm_campaign: string | null;
  interactions: LeadInteraction[];
}

export interface LeadInteraction {
  id: number;
  lead_id: number;
  user_id: number;
  type:
    | "call"
    | "whatsapp"
    | "email"
    | "visit"
    | "note"
    | "audio_note"
    | "stage_change"
    | "system";
  body: string | null;
  audio_url: string | null;
  transcription_status: "pending" | "processing" | "completed" | "failed" | null;
  transcription_text: string | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
}

export interface LeadReveal {
  lead_id: number;
  email: string | null;
  phone: string | null;
  revealed_at: string;
  expires_at: string;
}

export interface PaginatedLeads {
  items: Lead[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface LeadFiltersState {
  stage: LeadStage[];
  source: LeadSource[];
  score_label: ScoreLabel[];
  tags: string[];
  owner_id: number | null;
  development_id: number | null;
  date_from: string | null;
  date_to: string | null;
  search: string;
  without_contact_hours: number | null;
  order_by: string;
  order_dir: "asc" | "desc";
}

// React Native: colors as hex
export const STAGE_CONFIG: Record<
  LeadStage,
  { label: string; bg: string; text: string; badge: string }
> = {
  new: { label: "Novos", bg: "#f1f5f9", text: "#334155", badge: "#e2e8f0" },
  contacted: { label: "Contactados", bg: "#eff6ff", text: "#1d4ed8", badge: "#dbeafe" },
  qualified: { label: "Qualificados", bg: "#f5f3ff", text: "#6d28d9", badge: "#ede9fe" },
  visit_scheduled: { label: "Visita Agend.", bg: "#fffbeb", text: "#b45309", badge: "#fef3c7" },
  proposal: { label: "Proposta", bg: "#fff7ed", text: "#c2410c", badge: "#ffedd5" },
  negotiating: { label: "Negociação", bg: "#fdf2f8", text: "#be185d", badge: "#fce7f3" },
  won: { label: "Ganhos", bg: "#f0fdf4", text: "#15803d", badge: "#dcfce7" },
  lost: { label: "Perdidos", bg: "#fef2f2", text: "#b91c1c", badge: "#fee2e2" },
};

export const SCORE_CONFIG: Record<ScoreLabel, { label: string; bg: string; text: string; dot: string }> = {
  cold: { label: "Frio", bg: "#dbeafe", text: "#1d4ed8", dot: "#60a5fa" },
  warm: { label: "Morno", bg: "#fef3c7", text: "#b45309", dot: "#fbbf24" },
  hot: { label: "Quente", bg: "#fee2e2", text: "#b91c1c", dot: "#ef4444" },
};

export const SOURCE_LABELS: Record<LeadSource, string> = {
  facebook: "Facebook",
  instagram: "Instagram",
  vivareal: "VivaReal",
  zapimoveis: "Zap Imóveis",
  olx: "OLX",
  site: "Site",
  whatsapp: "WhatsApp",
  manual: "Manual",
  indicacao: "Indicação",
  outro: "Outro",
};

export const ALLOWED_TRANSITIONS: Record<LeadStage, LeadStage[]> = {
  new: ["contacted", "lost"],
  contacted: ["qualified", "lost"],
  qualified: ["visit_scheduled", "lost"],
  visit_scheduled: ["proposal", "lost"],
  proposal: ["negotiating", "lost"],
  negotiating: ["won", "lost"],
  won: [],
  lost: [],
};

export const STAGE_ORDER: LeadStage[] = [
  "new",
  "contacted",
  "qualified",
  "visit_scheduled",
  "proposal",
  "negotiating",
  "won",
  "lost",
];

// --- Mobile-specific types ---

export interface RouletteAssignment {
  id: number;
  lead_id: number;
  lead_name: string;
  source: LeadSource;
  score_label: ScoreLabel | null;
  timer_seconds: number;
  assigned_at: string;
  expires_at: string;
  whatsapp_link?: string;
}

export interface AcceptResponse {
  assignment_id: number;
  lead_id: number;
  lead_name: string;
  whatsapp_link: string;
  accepted_at: string;
}

export interface AudioUploadResponse {
  interaction_id: number;
  status: "processing";
}

export interface TranscriptionResponse {
  interaction_id: number;
  transcription_status: "pending" | "processing" | "completed" | "failed";
  transcription_text: string | null;
}
