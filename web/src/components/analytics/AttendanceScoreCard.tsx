import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { AttendanceAuditDTO } from "@/types/ai";

interface AttendanceScoreCardProps {
  userId: number;
  title?: string;
}

export function AttendanceScoreCard({ userId, title = "Sua qualidade de atendimento (IA)" }: AttendanceScoreCardProps) {
  const { data = [], isLoading, isError } = useQuery({
    queryKey: ["ai", "audits", userId, "card"],
    queryFn: () => api.get<AttendanceAuditDTO[]>(`/ai/users/${userId}/attendance-audits?limit=1`).then((r) => r.data),
    enabled: userId > 0,
    retry: false,
  });

  const latest = data[0];

  if (isLoading) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-500">Carregando…</div>
    );
  }

  if (isError || !latest) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-500">
        Nenhuma auditoria de atendimento ainda.
      </div>
    );
  }

  const sub = [
    { k: "Saudação", v: latest.score_greeting },
    { k: "Qualificação", v: latest.score_qualification },
    { k: "Pitch", v: latest.score_pitch },
    { k: "Objeções", v: latest.score_objection },
    { k: "Próximo passo", v: latest.score_next_step },
  ];

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      <p className="mt-3 text-3xl font-bold text-violet-700">{latest.overall_score.toFixed(1)}</p>
      <p className="text-xs text-slate-500">Última auditoria · escala 0–10</p>
      <div className="mt-4 grid grid-cols-2 gap-2 text-xs">
        {sub.map((s) => (
          <div key={s.k} className="flex justify-between gap-2 rounded bg-slate-50 px-2 py-1">
            <span className="text-slate-600">{s.k}</span>
            <span className="font-medium text-slate-900">{s.v != null ? s.v.toFixed(1) : "—"}</span>
          </div>
        ))}
      </div>
      {latest.feedback && <p className="mt-4 text-sm text-slate-700">{latest.feedback}</p>}
    </div>
  );
}
