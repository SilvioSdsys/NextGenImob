import { formatDistanceToNow } from "date-fns";
import { ptBR } from "date-fns/locale";
import type { Lead, LeadStage } from "../types/leads";
import { ALLOWED_TRANSITIONS } from "../types/leads";

export function formatRelativeTime(isoDate: string): string {
  try {
    return formatDistanceToNow(new Date(isoDate), { addSuffix: true, locale: ptBR });
  } catch {
    return "";
  }
}

/** Compact for list items: "2h", "3d", "agora" */
export function formatRelativeShort(isoDate: string): string {
  try {
    const d = new Date(isoDate);
    const now = Date.now();
    const diffMs = now - d.getTime();
    const diffM = Math.floor(diffMs / 60000);
    const diffH = Math.floor(diffMs / 3600000);
    const diffD = Math.floor(diffMs / 86400000);
    if (diffM < 1) return "agora";
    if (diffM < 60) return `${diffM}m`;
    if (diffH < 24) return `${diffH}h`;
    if (diffD < 7) return `${diffD}d`;
    return formatDistanceToNow(d, { addSuffix: false, locale: ptBR });
  } catch {
    return "";
  }
}

export function isLeadOverdue(lead: Lead, hours: number = 24): boolean {
  if (lead.stage === "won" || lead.stage === "lost") return false;
  if (!lead.last_contact_at) return true;
  const cutoff = Date.now() - hours * 60 * 60 * 1000;
  return new Date(lead.last_contact_at).getTime() < cutoff;
}

export function isStageTransitionAllowed(from: LeadStage, to: LeadStage): boolean {
  return (ALLOWED_TRANSITIONS[from] ?? []).includes(to);
}

/** Deterministic color from string for avatar/tags */
export function stringToColor(str: string): string {
  let h = 0;
  for (let i = 0; i < str.length; i++) h = str.charCodeAt(i) + ((h << 5) - h);
  h = Math.abs(h) % 360;
  return `hsl(${h}, 55%, 45%)`;
}

export function getInitials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .map((s) => s[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);
}

export function calcSecondsLeft(expiresAt: string): number {
  return Math.max(0, Math.floor((new Date(expiresAt).getTime() - Date.now()) / 1000));
}
