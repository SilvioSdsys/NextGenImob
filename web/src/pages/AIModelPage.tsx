import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Brain, Loader2, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { usePermission } from "@/hooks/usePermission";
import type { BillingSubscriptionResponse } from "@/types/billing";
import type { AIModelStatus, TrainModelResponse } from "@/types/ai";
import { Button } from "@/components/ui/Button";

export function AIModelPage() {
  const queryClient = useQueryClient();
  const canManage = usePermission("billing:manage");

  const { data: subscription, isLoading: subLoading } = useQuery({
    queryKey: ["billing", "subscription"],
    queryFn: () => api.get<BillingSubscriptionResponse>("/billing/subscription").then((r) => r.data),
    staleTime: 60_000,
  });

  const hasAi = subscription?.features_enabled?.includes("analytics_ai") ?? false;

  const {
    data: status,
    isLoading: statusLoading,
    refetch,
    isFetching,
    isError: statusError,
  } = useQuery({
    queryKey: ["ai", "model-status"],
    queryFn: () => api.get<AIModelStatus>("/ai/model/status").then((r) => r.data),
    enabled: hasAi,
    staleTime: 30_000,
    retry: false,
  });

  const trainMutation = useMutation({
    mutationFn: () => api.post<TrainModelResponse>("/ai/train"),
    onSuccess: (res) => {
      toast.success(res.data.message ?? "Treino enfileirado.");
      void queryClient.invalidateQueries({ queryKey: ["ai", "model-status"] });
      window.setTimeout(() => {
        void queryClient.invalidateQueries({ queryKey: ["ai", "model-status"] });
      }, 30_000);
    },
    onError: () => toast.error("Não foi possível iniciar o treino. Verifique permissões e plano."),
  });

  if (subLoading) {
    return (
      <div className="flex items-center gap-2 text-slate-500">
        <Loader2 className="h-5 w-5 animate-spin" /> Carregando…
      </div>
    );
  }

  if (!hasAi) {
    return (
      <div className="mx-auto max-w-lg space-y-4 rounded-xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="flex items-center gap-3">
          <Brain className="h-10 w-10 text-slate-400" />
          <div>
            <h1 className="text-lg font-semibold text-slate-900">Modelo de lead scoring (IA)</h1>
            <p className="text-sm text-slate-600">
              Disponível no plano Enterprise com a feature <code className="rounded bg-slate-100 px-1">analytics_ai</code>.
            </p>
          </div>
        </div>
        <p className="text-sm text-slate-500">
          Faça upgrade do plano para treinar modelos preditivos por tenant e ver temperatura de compra avançada.
        </p>
      </div>
    );
  }

  const active = status?.status === "active";

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Modelo de lead scoring</h1>
          <p className="mt-1 text-sm text-slate-600">
            Gradient Boosting treinado com o histórico do seu tenant. O treino roda em segundo plano (Celery).
          </p>
        </div>
        <Brain className="h-10 w-10 shrink-0 text-violet-500" aria-hidden />
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        {statusError ? (
          <p className="text-sm text-red-600">
            Não foi possível carregar o status do modelo. Confirme se o plano inclui IA e se você tem permissão de
            leitura de leads.
          </p>
        ) : statusLoading && !status ? (
          <div className="flex items-center gap-2 text-slate-500">
            <Loader2 className="h-5 w-5 animate-spin" /> Carregando status…
          </div>
        ) : status?.status === "no_model" ? (
          <div className="space-y-4">
            <p className="text-slate-700">{status.message}</p>
            {canManage ? (
              <Button
                type="button"
                disabled={trainMutation.isPending}
                onClick={() => trainMutation.mutate()}
              >
                {trainMutation.isPending ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Enfileirando…
                  </>
                ) : (
                  "Treinar agora"
                )}
              </Button>
            ) : (
              <p className="text-sm text-slate-500">Apenas quem tem permissão de faturamento pode disparar o treino.</p>
            )}
          </div>
        ) : status?.status === "active" ? (
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-slate-500">Status</dt>
              <dd className="font-medium text-emerald-700">Ativo</dd>
            </div>
            <div>
              <dt className="text-slate-500">Versão</dt>
              <dd className="font-mono text-slate-900">{status.version}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Acurácia (validação)</dt>
              <dd className="text-slate-900">
                {status.accuracy != null ? `${(status.accuracy * 100).toFixed(1)}%` : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Amostras no treino</dt>
              <dd className="text-slate-900">{status.trained_on_count ?? "—"}</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-slate-500">Treinado em</dt>
              <dd className="text-slate-900">
                {status.created_at ? new Date(status.created_at).toLocaleString("pt-BR") : "—"}
              </dd>
            </div>
          </dl>
        ) : null}

        {active && (
          <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-6">
            <Button type="button" variant="outline" size="sm" disabled={isFetching} onClick={() => void refetch()}>
              <RefreshCw className={`mr-2 h-4 w-4 ${isFetching ? "animate-spin" : ""}`} />
              Atualizar status
            </Button>
            {canManage && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={trainMutation.isPending}
                onClick={() => trainMutation.mutate()}
              >
                Re-treinar modelo
              </Button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
