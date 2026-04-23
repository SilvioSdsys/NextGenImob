import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import type { AILeadScoreDTO, AttendanceAuditDTO, SentimentAlertDTO } from "@/types/ai";
import { TemperatureBadge } from "./TemperatureBadge";
import { SentimentBadge } from "./SentimentBadge";

interface LeadIAPanelProps {
  leadId: number;
  ownerId: number | null;
  scoreLabel: string | null;
}

export function LeadIAPanel({ leadId, ownerId, scoreLabel }: LeadIAPanelProps) {
  const scoreQ = useQuery({
    queryKey: ["ai", "lead-score", leadId],
    queryFn: () => api.get<AILeadScoreDTO>(`/ai/leads/${leadId}/score`).then((r) => r.data),
    retry: false,
  });

  const sentQ = useQuery({
    queryKey: ["ai", "sentiments", leadId],
    queryFn: () => api.get<SentimentAlertDTO[]>(`/ai/leads/${leadId}/sentiment?limit=5`).then((r) => r.data),
    retry: false,
  });

  const auditQ = useQuery({
    queryKey: ["ai", "audits", ownerId],
    queryFn: () =>
      api.get<AttendanceAuditDTO[]>(`/ai/users/${ownerId}/attendance-audits?limit=3`).then((r) => r.data),
    enabled: ownerId != null,
    retry: false,
  });

  return (
    <div className="space-y-6 text-sm">
      <section>
        <h3 className="mb-2 font-semibold text-slate-800">Temperatura (lead scoring)</h3>
        <div className="flex flex-wrap items-center gap-2">
          <TemperatureBadge temperature={scoreLabel} />
          {scoreQ.isLoading && <span className="text-slate-500">Carregando score…</span>}
          {scoreQ.isError && <span className="text-slate-500">Score ML ainda não disponível.</span>}
          {scoreQ.data && (
            <span className="text-slate-600">
              Score {Math.round(scoreQ.data.score * 100)}% · modelo {scoreQ.data.model_version ?? "—"}
            </span>
          )}
        </div>
      </section>

      <section>
        <h3 className="mb-2 font-semibold text-slate-800">Sentimento (últimas interações)</h3>
        {sentQ.isLoading && <p className="text-slate-500">Carregando…</p>}
        {sentQ.isError && <p className="text-slate-500">Nenhum dado de sentimento ainda.</p>}
        {sentQ.data && sentQ.data.length === 0 && (
          <p className="text-slate-500">Aguardando análise das próximas interações.</p>
        )}
        <ul className="space-y-2">
          {(sentQ.data ?? []).map((s) => (
            <li key={s.id} className="rounded-md border border-slate-100 bg-slate-50/80 p-2">
              <div className="flex flex-wrap items-center gap-2">
                <SentimentBadge sentiment={s.sentiment} />
                <span className="text-xs text-slate-500">
                  {(s.confidence * 100).toFixed(0)}% confiança
                </span>
              </div>
              {s.summary && <p className="mt-1 text-slate-600">{s.summary}</p>}
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h3 className="mb-2 font-semibold text-slate-800">Auditoria de atendimento</h3>
        {!ownerId && <p className="text-slate-500">Lead sem corretor atribuído.</p>}
        {ownerId != null && auditQ.isLoading && <p className="text-slate-500">Carregando…</p>}
        {ownerId != null && auditQ.isError && (
          <p className="text-slate-500">Sem auditorias ou sem permissão para este corretor.</p>
        )}
        {(auditQ.data ?? []).slice(0, 1).map((a) => (
          <div key={a.id} className="rounded-md border border-violet-100 bg-violet-50/50 p-3">
            <p className="font-medium text-violet-900">Nota geral: {a.overall_score.toFixed(1)} / 10</p>
            {a.feedback && <p className="mt-2 text-slate-700">{a.feedback}</p>}
            {a.improvement_tips && a.improvement_tips.length > 0 && (
              <ul className="mt-2 list-inside list-disc text-xs text-slate-600">
                {a.improvement_tips.map((t, i) => (
                  <li key={i}>{t}</li>
                ))}
              </ul>
            )}
          </div>
        ))}
        {ownerId != null && !auditQ.isLoading && (auditQ.data?.length ?? 0) === 0 && !auditQ.isError && (
          <p className="text-slate-500">Nenhuma auditoria registrada ainda.</p>
        )}
      </section>
    </div>
  );
}
