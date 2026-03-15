import { useDraggable } from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { AlertCircle, GripVertical } from "lucide-react";
import type { Lead } from "../../types/leads";
import { STAGE_CONFIG, SCORE_CONFIG, SOURCE_LABELS } from "../../types/leads";
import { formatRelativeTime, isLeadOverdue } from "../../lib/leads-utils";
import { useLeadsStore } from "../../store/leads";
import { LeadTagChips } from "./LeadTagChips";
import { ALLOWED_TRANSITIONS } from "../../types/leads";

interface LeadCardProps {
  lead: Lead;
  isDragging?: boolean;
  isOverlay?: boolean;
  onCardClick?: (leadId: number) => void;
}

export function LeadCard({ lead, isDragging, isOverlay, onCardClick }: LeadCardProps) {
  const openDrawer = useLeadsStore((s) => s.openDrawer);
  const isFinal = lead.stage === "won" || lead.stage === "lost";
  const canDrag = !isFinal && ALLOWED_TRANSITIONS[lead.stage]?.length > 0;

  const draggable = useDraggable({
    id: `lead-${lead.id}`,
    data: { lead },
    disabled: !canDrag || isOverlay,
  });

  const setNodeRef = isOverlay ? undefined : draggable.setNodeRef;
  const style = draggable.transform
    ? { transform: CSS.Translate.toString(draggable.transform) }
    : undefined;
  const listeners = isOverlay ? {} : draggable.listeners;
  const attributes = isOverlay ? {} : draggable.attributes;

  const handleClick = () => {
    if (isOverlay) return;
    if (onCardClick) onCardClick(lead.id);
    else openDrawer(lead.id);
  };

  const overdue = isLeadOverdue(lead, 24);
  const stageConf = STAGE_CONFIG[lead.stage] ?? STAGE_CONFIG.new;
  const scoreConf = lead.score_label ? SCORE_CONFIG[lead.score_label] : null;
  const sourceLabel = SOURCE_LABELS[lead.source] ?? lead.source;

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={`rounded-lg border bg-white p-3 shadow-sm transition-shadow ${
        isDragging ? "opacity-40" : "hover:shadow"
      } ${overdue ? "border-l-4 border-l-red-500" : ""} ${!canDrag ? "cursor-default" : "cursor-grab active:cursor-grabbing"}`}
      onClick={handleClick}
      {...(isOverlay ? {} : { ...listeners, ...attributes })}
    >
      <div className="flex items-start gap-2">
        {canDrag && (
          <span className="touch-none shrink-0 text-slate-400" aria-hidden>
            <GripVertical className="h-4 w-4" />
          </span>
        )}
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <span className="truncate font-medium text-slate-900">{lead.name}</span>
            {scoreConf && (
              <span className={`shrink-0 rounded px-1.5 py-0.5 text-xs ${scoreConf.color}`}>
                {lead.score_label === "hot" && "🔥"}
                {lead.score_label === "warm" && "☀️"}
                {lead.score_label === "cold" && "❄️"} {scoreConf.label}
              </span>
            )}
          </div>
          <div className="mt-1 flex items-center gap-2 text-xs text-slate-500">
            <span className={stageConf.badgeColor + " rounded px-1"}>{sourceLabel}</span>
            <span>{formatRelativeTime(lead.created_at)}</span>
          </div>
          <div className="mt-2">
            <LeadTagChips tags={lead.tags ?? []} max={3} />
          </div>
          {lead.owner_id != null && (
            <div className="mt-2 text-xs text-slate-500">
              👤 Corretor {lead.owner_id}
            </div>
          )}
          {overdue && (
            <div
              className="mt-2 flex items-center gap-1 text-xs text-red-600"
              title="Sem contato há mais de 24h"
            >
              <AlertCircle className="h-3.5 w-3.5" /> Sem contato há 24h+
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
