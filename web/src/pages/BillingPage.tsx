import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { usePermission } from "@/hooks/usePermission";
import type { BillingSubscriptionResponse, CreditBalanceResponse, CreditType, Invoice } from "@/types/billing";
import { PlanCard } from "@/components/billing/PlanCard";
import { CreditsPanel } from "@/components/billing/CreditsPanel";
import { InvoicesTable } from "@/components/billing/InvoicesTable";
import { CreditHistoryTable } from "@/components/billing/CreditHistoryTable";
import { UpgradeModal } from "@/components/billing/UpgradeModal";
import { CreditPurchaseModal } from "@/components/billing/CreditPurchaseModal";

function PageSkeleton() {
  return (
    <div className="max-w-4xl space-y-4 p-2">
      <div className="h-8 w-48 animate-pulse rounded bg-slate-200" />
      <div className="h-40 animate-pulse rounded-xl bg-slate-200" />
    </div>
  );
}

export function BillingPage() {
  const queryClient = useQueryClient();
  const canManage = usePermission("billing:manage");
  const [upgradeOpen, setUpgradeOpen] = useState(false);
  const [creditPurchaseOpen, setCreditPurchaseOpen] = useState<CreditType | null>(null);

  const { data: subscription, isLoading: subLoading } = useQuery({
    queryKey: ["billing", "subscription"],
    queryFn: () => api.get<BillingSubscriptionResponse>("/billing/subscription").then((r) => r.data),
    staleTime: 60_000,
  });

  const showCreditsPanel =
    !!subscription &&
    subscription.plan_name !== "Starter" &&
    subscription.features_enabled.includes("whatsapp");

  const { data: credits, isLoading: credLoading, isError: credError } = useQuery({
    queryKey: ["billing", "credits"],
    queryFn: () => api.get<CreditBalanceResponse>("/billing/credits").then((r) => r.data),
    staleTime: 60_000,
    enabled: showCreditsPanel,
    retry: false,
  });

  const { data: invoices = [] } = useQuery({
    queryKey: ["billing", "invoices"],
    queryFn: () => api.get<Invoice[]>("/billing/invoices").then((r) => r.data),
    staleTime: 300_000,
    retry: false,
  });

  const invalidateBillingUi = () => {
    void queryClient.invalidateQueries({ queryKey: ["billing", "subscription"] });
    void queryClient.invalidateQueries({ queryKey: ["billing", "tenant-billing-status"] });
  };

  const upgradeMutation = useMutation({
    mutationFn: (planName: string) =>
      api.post<{ checkout_url?: string; mock?: boolean }>("/billing/upgrade", { plan_name: planName }),
    onSuccess: (res) => {
      const url = res.data.checkout_url;
      if (url) {
        window.open(url, "_blank", "noopener,noreferrer");
        toast.message("Redirecionando para checkout…");
      } else {
        toast.success("Solicitação de upgrade registrada.");
      }
      setUpgradeOpen(false);
      invalidateBillingUi();
    },
    onError: () => toast.error("Não foi possível iniciar o upgrade."),
  });

  const cancelMutation = useMutation({
    mutationFn: () => api.post<{ message?: string }>("/billing/cancel"),
    onSuccess: () => {
      toast.success("Cancelamento agendado para o fim do período.");
      invalidateBillingUi();
    },
    onError: () => toast.error("Não foi possível cancelar a assinatura."),
  });

  if (subLoading) return <PageSkeleton />;
  if (!subscription) return <p className="text-sm text-slate-600">Não foi possível carregar a assinatura.</p>;

  const readOnly = subscription.status === "grace_period" || !canManage;

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-2">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Faturamento</h1>
        <p className="text-sm text-slate-500">Plano, créditos, faturas e consumo.</p>
      </div>

      <PlanCard
        subscription={subscription}
        onUpgrade={() => setUpgradeOpen(true)}
        onCancel={() => cancelMutation.mutate()}
        readOnly={readOnly}
      />

      {subscription.plan_name === "Starter" && (
        <p className="text-sm text-slate-500">
          Créditos pay-per-use e pacotes adicionais ficam disponíveis a partir do plano Professional.
        </p>
      )}

      {showCreditsPanel && credLoading && <p className="text-sm text-slate-500">Carregando créditos…</p>}
      {showCreditsPanel && credError && (
        <p className="text-sm text-red-500">Não foi possível carregar o saldo de créditos.</p>
      )}
      {showCreditsPanel && credits && (
        <CreditsPanel
          credits={credits}
          readOnly={readOnly}
          onPurchase={(t) => setCreditPurchaseOpen(t)}
        />
      )}

      <InvoicesTable invoices={invoices} />

      <CreditHistoryTable />

      <UpgradeModal
        open={upgradeOpen}
        onClose={() => setUpgradeOpen(false)}
        currentPlan={subscription.plan_name}
        onSelectPlan={(plan) => upgradeMutation.mutate(plan)}
        isPending={upgradeMutation.isPending}
      />

      <CreditPurchaseModal creditType={creditPurchaseOpen} onClose={() => setCreditPurchaseOpen(null)} />
    </div>
  );
}
