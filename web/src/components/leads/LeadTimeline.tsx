import { format } from "date-fns";
import { ptBR } from "date-fns/locale";
import type { LeadInteraction } from "../../types/leads";
import { truncateBody } from "../../lib/leads-utils";

interface LeadTimelineProps {
  interactions: LeadInteraction[];
}

const TYPE_ICON: Record<string, string> = {
  note: "📝",
  call: "📞",
  whatsapp: "💬",
  email: "📧",
  visit: "📍",
  audio_note: "🎙",
  stage_change: "↗",
  system: "⚙️",
};

function formatDateHeader(iso: string): string {
  const d = new Date(iso);
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const yesterday = new Date(today);
  yesterday.setDate(yesterday.getDate() - 1);
  const dDay = new Date(d);
  dDay.setHours(0, 0, 0, 0);
  if (dDay.getTime() === today.getTime()) return "Hoje";
  if (dDay.getTime() === yesterday.getTime()) return "Ontem";
  return format(d, "d 'de' MMMM", { locale: ptBR });
}

export function LeadTimeline({ interactions }: LeadTimelineProps) {
  let lastDate = "";
  const rows: { dateHeader?: string; item: LeadInteraction }[] = [];
  for (const i of interactions) {
    const dateKey = i.created_at.slice(0, 10);
    if (dateKey !== lastDate) {
      lastDate = dateKey;
      rows.push({ dateHeader: formatDateHeader(i.created_at), item: i });
    } else {
      rows.push({ item: i });
    }
  }

  return (
    <div className="space-y-3">
      {rows.map(({ dateHeader, item }) => (
        <div key={item.id}>
          {dateHeader && (
            <div className="mb-2 text-xs font-medium text-slate-500">{dateHeader}</div>
          )}
          <div
            className={`rounded-lg border p-2 text-sm ${
              item.type === "stage_change" ? "bg-blue-50" : item.type === "system" ? "bg-slate-50" : "bg-white"
            }`}
          >
            <div className="flex gap-2">
              <span>{TYPE_ICON[item.type] ?? "•"}</span>
              <div className="min-w-0 flex-1">
                {item.type === "note" && <>Nota: {item.body ?? ""}</>}
                {item.type === "call" && (
                  <>Ligação {item.metadata?.answered ? "atendida" : "não atendida"} {item.metadata?.duration_seconds != null && ` ${item.metadata.duration_seconds}s`}</>
                )}
                {item.type === "whatsapp" && <>WhatsApp: {truncateBody(item.body, 80)}</>}
                {item.type === "email" && <>Email: {truncateBody(item.body, 80)}</>}
                {item.type === "visit" && (
                  <>Visita agendada: {item.metadata?.scheduled_at ? String(item.metadata.scheduled_at) : ""}</>
                )}
                {item.type === "audio_note" && (
                  <>
                    Nota de voz {item.metadata?.duration_seconds != null ? `${item.metadata.duration_seconds}s` : ""}
                    {item.transcription_status === "pending" || item.transcription_status === "processing" ? (
                      <span className="text-slate-500"> — Transcrevendo...</span>
                    ) : item.transcription_status === "completed" && item.transcription_text ? (
                      <div className="mt-1 text-slate-600">{item.transcription_text}</div>
                    ) : item.transcription_status === "failed" ? (
                      <span className="text-red-600"> — Transcrição falhou.</span>
                    ) : null}
                  </>
                )}
                {item.type === "stage_change" && (
                  <>Stage alterado: {(item.metadata?.from as string) ?? "?"} → {(item.metadata?.to as string) ?? "?"}</>
                )}
                {item.type === "system" && <span className="text-slate-600">{item.body ?? ""}</span>}
                <div className="mt-1 text-xs text-slate-400">
                  {format(new Date(item.created_at), "HH:mm", { locale: ptBR })}
                </div>
              </div>
            </div>
          </div>
        </div>
      ))}
      {interactions.length === 0 && (
        <p className="py-4 text-center text-sm text-slate-500">Nenhuma interação ainda.</p>
      )}
    </div>
  );
}
