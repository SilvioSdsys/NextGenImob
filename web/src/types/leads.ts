export type LeadStage =
  | "new"
  | "contacted"
  | "qualified"
  | "visit_scheduled"
  | "visiting"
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

export type ScoreLabel = "cold" | "warm" | "hot" | "urgent";

export interface Lead {
  id: number;
  name: string;
  email_masked: string | null;
  phone_masked: string | null;
  source: LeadSource;
  stage: LeadStage;
  owner_id: number | null;
  owner_name: string | null;
  development_id: number | null;
  score: number | null;
  score_label: ScoreLabel | null;
  /** Último sentimento IA (Enterprise / analytics_ai), se houver */
  latest_sentiment?: string | null;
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

export const STAGE_CONFIG: Record<
  LeadStage,
  { label: string; color: string; textColor: string; badgeColor: string }
> = {
  new: { label: "Novo", color: "bg-slate-100", textColor: "text-slate-700", badgeColor: "bg-slate-200" },
  contacted: { label: "Contactado", color: "bg-blue-50", textColor: "text-blue-700", badgeColor: "bg-blue-100" },
  qualified: { label: "Qualificado", color: "bg-violet-50", textColor: "text-violet-700", badgeColor: "bg-violet-100" },
  visit_scheduled: { label: "Visita Agendada", color: "bg-amber-50", textColor: "text-amber-700", badgeColor: "bg-amber-100" },
  visiting: { label: "Em Visita", color: "bg-lime-50", textColor: "text-lime-800", badgeColor: "bg-lime-100" },
  proposal: { label: "Proposta", color: "bg-orange-50", textColor: "text-orange-700", badgeColor: "bg-orange-100" },
  negotiating: { label: "Negociação", color: "bg-pink-50", textColor: "text-pink-700", badgeColor: "bg-pink-100" },
  won: { label: "Ganho", color: "bg-green-50", textColor: "text-green-700", badgeColor: "bg-green-100" },
  lost: { label: "Perdido", color: "bg-red-50", textColor: "text-red-700", badgeColor: "bg-red-100" },
};

export const SCORE_CONFIG: Record<ScoreLabel, { label: string; color: string; dot: string }> = {
  cold: { label: "Frio", color: "bg-blue-100 text-blue-700", dot: "bg-blue-400" },
  warm: { label: "Morno", color: "bg-amber-100 text-amber-700", dot: "bg-amber-400" },
  hot: { label: "Quente", color: "bg-red-100 text-red-700", dot: "bg-red-500" },
  urgent: { label: "Urgente", color: "bg-rose-100 text-rose-800", dot: "bg-rose-600" },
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
  visit_scheduled: ["visiting", "proposal", "lost"],
  visiting: ["proposal", "negotiating", "lost"],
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
  "visiting",
  "proposal",
  "negotiating",
  "won",
  "lost",
];
