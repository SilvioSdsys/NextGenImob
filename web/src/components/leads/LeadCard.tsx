import { useDraggable } from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { AlertCircle, GripVertical } from "lucide-react";
import type { Lead, ScoreLabel } from "../../types/leads";
import { SOURCE_LABELS } from "../../types/leads";
import { formatRelativeTime, isLeadOverdue } from "../../lib/leads-utils";
import { useLeadsStore } from "../../store/leads";
import { ALLOWED_TRANSITIONS } from "../../types/leads";

const TEMP_EMOJI: Record<ScoreLabel, string> = {
  cold: "❄️",
  warm: "🌤️",
  hot: "🔥",
  urgent: "⚡",
};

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
  const sourceLabel = SOURCE_LABELS[lead.source] ?? lead.source;
  const tempEmoji =
    lead.score_label && TEMP_EMOJI[lead.score_label as ScoreLabel]
      ? TEMP_EMOJI[lead.score_label as ScoreLabel]
      : null;
  const tags = lead.tags ?? [];

  return (
    <div
      ref={setNodeRef}
      style={style}
      className={[
        "select-none rounded-lg border border-gray-100 bg-white p-2.5",
        "flex flex-col gap-1.5 transition-all duration-150",
        "cursor-pointer hover:border-blue-200 hover:shadow-sm",
        isDragging ? "rotate-1 opacity-40 shadow-lg" : "",
        overdue ? "border-l-2 border-l-red-400" : "",
        !canDrag ? "cursor-default" : "cursor-grab active:cursor-grabbing",
      ].join(" ")}
      onClick={handleClick}
      {...(isOverlay ? {} : { ...listeners, ...attributes })}
    >
      <div className="flex items-start gap-1.5">
        {canDrag && (
          <span className="touch-none mt-0.5 shrink-0 text-slate-400" aria-hidden>
            <GripVertical className="h-4 w-4" />
          </span>
        )}
        {tempEmoji != null && (
          <span className="mt-0.5 shrink-0 text-sm leading-none" aria-hidden>
            {tempEmoji}
          </span>
        )}
        <span className="line-clamp-2 min-w-0 flex-1 text-sm font-medium leading-snug text-gray-900">
          {lead.name}
        </span>
      </div>

      <div className="flex items-center justify-between gap-1 text-xs text-gray-400">
        <span className="min-w-0 truncate">{sourceLabel}</span>
        <span className="shrink-0 whitespace-nowrap">{formatRelativeTime(lead.created_at)}</span>
      </div>

      {tags.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {tags.slice(0, 2).map((tag) => (
            <span
              key={tag}
              className="max-w-[80px] truncate rounded bg-blue-50 px-1.5 py-0.5 text-xs text-blue-600"
            >
              #{tag}
            </span>
          ))}
          {tags.length > 2 && <span className="text-xs text-gray-400">+{tags.length - 2}</span>}
        </div>
      )}

      {lead.owner_name && (
        <div className="flex items-center gap-1 text-xs text-gray-400">
          <span className="min-w-0 truncate">
            👤 {lead.owner_name}
          </span>
        </div>
      )}

      {overdue && (
        <div className="flex items-center gap-1 text-xs font-medium text-red-500" title="Sem contato há mais de 24h">
          <AlertCircle className="h-3.5 w-3.5 shrink-0" />
          <span>Sem contato há 24h+</span>
        </div>
      )}
    </div>
  );
}
