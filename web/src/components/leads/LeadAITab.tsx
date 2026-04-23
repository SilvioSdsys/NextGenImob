import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import type { AILeadScoreDTO, AttendanceAuditDTO, SentimentAlertDTO } from "@/types/ai";
import { TemperatureBadge } from "./TemperatureBadge";
import { SentimentBadge } from "./SentimentBadge";
import { useHasFeature } from "@/hooks/usePermission";

interface LeadAITabProps {
  leadId: number;
  ownerId: number | null;
  scoreLabel: string | null;
}

export function LeadAITab({ leadId, ownerId, scoreLabel }: LeadAITabProps) {
  const hasAi = useHasFeature("analytics_ai");

  const { data: aiScore, isError: scoreErr, isLoading: scoreLoading } = useQuery({
    queryKey: ["ai", "lead-score", leadId],
    queryFn: () => api.get<AILeadScoreDTO>(`/ai/leads/${leadId}/score`).then((r) => r.data),
    enabled: hasAi,
    staleTime: 60_000,
    retry: false,
  });

  const { data: sentimentHistory } = useQuery({
    queryKey: ["ai", "sentiments", leadId],
    queryFn: () => api.get<SentimentAlertDTO[]>(`/ai/leads/${leadId}/sentiment?limit=5`).then((r) => r.data),
    enabled: hasAi,
    staleTime: 60_000,
    retry: false,
  });

  const auditQ = useQuery({
    queryKey: ["ai", "audits", ownerId, leadId],
    queryFn: () =>
      api.get<AttendanceAuditDTO[]>(`/ai/users/${ownerId}/attendance-audits?limit=3`).then((r) => r.data),
    enabled: hasAi && ownerId != null,
    retry: false,
  });

  if (!hasAi) {
    return (
      <div className="py-8 text-center text-slate-400">
        <p className="text-sm">IA preditiva disponível no plano Enterprise.</p>
        <Link to="/settings/billing" className="mt-2 block text-sm text-blue-600 underline">
          Ver planos
        </Link>
      </div>
    );
  }

  const displayTemp = aiScore?.temperature ?? scoreLabel;

  return (
    <div className="space-y-6 p-1 text-sm">
      <section className="rounded-lg bg-slate-50 p-4">
        <p className="mb-2 text-xs text-slate-500">Score preditivo de conversão</p>
        {scoreLoading && <p className="text-sm text-slate-400">Carregando score…</p>}
        {!scoreLoading && scoreErr && (
          <p className="text-sm text-slate-500">Aguardando cálculo ou score ainda não disponível.</p>
        )}
        {!scoreErr && !scoreLoading && aiScore && (
          <div className="flex flex-wrap items-center gap-3">
            <TemperatureBadge temperature={displayTemp} />
            <div className="min-w-[120px] flex-1">
              <div className="h-2 w-full rounded-full bg-slate-200">
                <div
                  className="h-2 rounded-full bg-gradient-to-r from-blue-400 to-orange-500"
                  style={{ width: `${Math.round(aiScore.score * 100)}%` }}
                />
              </div>
            </div>
            <span className="text-sm font-medium text-slate-800">{Math.round(aiScore.score * 100)}%</span>
          </div>
        )}
        {!scoreErr && !scoreLoading && !aiScore && (
          <p className="text-sm text-slate-400">Score ainda não calculado para este lead.</p>
        )}
        {aiScore?.model_version && (
          <p className="mt-2 text-xs text-slate-400">Modelo: {aiScore.model_version}</p>
        )}
      </section>

      <section>
        <p className="mb-2 text-xs font-medium text-slate-500">Sentimento das últimas interações</p>
        {sentimentHistory && sentimentHistory.length > 0 ? (
          <ul className="space-y-2">
            {sentimentHistory.slice(0, 5).map((alert) => (
              <li key={alert.id} className="flex items-start gap-2 text-sm">
                <SentimentBadge sentiment={alert.sentiment} />
                <p className="flex-1 text-xs text-slate-600">{alert.summary ?? "—"}</p>
                <span className="whitespace-nowrap text-xs text-slate-400">
                  {new Date(alert.created_at).toLocaleDateString("pt-BR")}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-slate-400">Nenhuma análise disponível ainda.</p>
        )}
      </section>

      <section>
        <p className="mb-2 text-xs font-medium text-slate-500">Auditoria de atendimento</p>
        {!ownerId && <p className="text-sm text-slate-500">Lead sem corretor atribuído.</p>}
        {ownerId != null && auditQ.isLoading && <p className="text-slate-500">Carregando…</p>}
        {ownerId != null && auditQ.isError && (
          <p className="text-sm text-slate-500">Sem auditorias ou sem permissão para este corretor.</p>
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
          <p className="text-sm text-slate-500">Nenhuma auditoria registrada ainda.</p>
        )}
      </section>
    </div>
  );
}
