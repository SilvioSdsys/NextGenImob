import { formatDistanceToNow } from "date-fns";
import { ptBR } from "date-fns/locale";
import type { Lead, LeadStage } from "../types/leads";

export function formatRelativeTime(isoDate: string): string {
  try {
    const date = new Date(isoDate);
    return formatDistanceToNow(date, { addSuffix: true, locale: ptBR });
  } catch {
    return "—";
  }
}

export function formatVGV(value: number): string {
  if (value >= 1_000_000) {
    return `R$ ${(value / 1_000_000).toFixed(1).replace(".", ",")}M`;
  }
  if (value >= 1_000) {
    return `R$ ${(value / 1_000).toFixed(0)}k`;
  }
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
    maximumFractionDigits: 0,
  }).format(value);
}

export function calcRevealSecondsLeft(expiresAt: string): number {
  const end = new Date(expiresAt).getTime();
  const now = Date.now();
  return Math.max(0, Math.floor((end - now) / 1000));
}

export function isLeadOverdue(lead: Lead, hours: number = 24): boolean {
  if (lead.stage === "won" || lead.stage === "lost") return false;
  if (!lead.last_contact_at) return true;
  const last = new Date(lead.last_contact_at).getTime();
  const limit = Date.now() - hours * 60 * 60 * 1000;
  return last < limit;
}

export function isStageTransitionAllowed(from: LeadStage, to: LeadStage): boolean {
  const allowed: Record<LeadStage, LeadStage[]> = {
    new: ["contacted", "lost"],
    contacted: ["qualified", "lost"],
    qualified: ["visit_scheduled", "lost"],
    visit_scheduled: ["proposal", "lost"],
    proposal: ["negotiating", "lost"],
    negotiating: ["won", "lost"],
    won: [],
    lost: [],
  };
  return allowed[from]?.includes(to) ?? false;
}

const TAG_COLORS = [
  "bg-slate-200 text-slate-800",
  "bg-blue-200 text-blue-800",
  "bg-violet-200 text-violet-800",
  "bg-amber-200 text-amber-800",
  "bg-emerald-200 text-emerald-800",
  "bg-rose-200 text-rose-800",
];

export function tagColor(tag: string): string {
  let hash = 0;
  for (let i = 0; i < tag.length; i++) {
    hash = (hash << 5) - hash + tag.charCodeAt(i);
    hash |= 0;
  }
  const idx = Math.abs(hash) % TAG_COLORS.length;
  return TAG_COLORS[idx];
}

export function formatMaskedPhone(masked: string | null): string {
  if (masked == null || masked === "") return "Não informado";
  return masked;
}

export function truncateBody(body: string | null, maxLen: number = 80): string {
  if (body == null) return "";
  if (body.length <= maxLen) return body;
  return body.slice(0, maxLen) + "…";
}
