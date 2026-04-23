import type { BillingSubscriptionResponse, SubscriptionStatus } from "@/types/billing";
import { Button } from "@/components/ui/Button";

interface PlanCardProps {
  subscription: BillingSubscriptionResponse;
  onUpgrade: () => void;
  onCancel: () => void;
  readOnly: boolean;
}

const FEATURE_LABELS: { key: string; label: string }[] = [
  { key: "lead_engine", label: "Gestão de Leads" },
  { key: "inventory", label: "Espelho de Vendas" },
  { key: "digital_closing", label: "Fechamento Digital" },
  { key: "pos_venda", label: "Portal do Cliente" },
  { key: "analytics", label: "Analytics" },
  { key: "whatsapp", label: "WhatsApp API" },
  { key: "white_label", label: "White Label" },
];

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric" });
}

function planHasFeature(features: string[], key: string): boolean {
  if (features.includes(key)) return true;
  const aliases: Record<string, string[]> = {
    inventory: ["inventory", "inventory_basic"],
    analytics: ["analytics", "analytics_basic"],
  };
  return (aliases[key] ?? [key]).some((k) => features.includes(k));
}

function StatusBadge({ status }: { status: SubscriptionStatus }) {
  const colors: Record<SubscriptionStatus, string> = {
    active: "bg-emerald-100 text-emerald-800",
    past_due: "bg-amber-100 text-amber-900",
    grace_period: "bg-orange-100 text-orange-900",
    suspended: "bg-red-100 text-red-800",
    cancelled: "bg-slate-200 text-slate-700",
  };
  return (
    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${colors[status] ?? "bg-slate-100"}`}>
      {status}
    </span>
  );
}

export function PlanCard({ subscription, onUpgrade, onCancel, readOnly }: PlanCardProps) {
  const leadsPercent =
    subscription.leads_limit === -1 ? 0 : (subscription.leads_used_current_month / subscription.leads_limit) * 100;
  const isNearLimit = subscription.leads_limit !== -1 && leadsPercent > 80;

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">{subscription.plan_name}</h2>
          <p className="text-slate-500">
            {subscription.price_monthly_brl.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}/mês
          </p>
        </div>
        <StatusBadge status={subscription.status} />
      </div>

      {subscription.leads_limit !== -1 && (
        <div>
          <div className="mb-1 flex justify-between text-sm text-slate-600">
            <span>Leads este mês</span>
            <span className={isNearLimit ? "font-medium text-orange-600" : ""}>
              {subscription.leads_used_current_month} / {subscription.leads_limit}
            </span>
          </div>
          <div className="h-2 w-full rounded-full bg-slate-200">
            <div
              className={`h-2 rounded-full transition-all ${isNearLimit ? "bg-orange-500" : "bg-blue-500"}`}
              style={{ width: `${Math.min(leadsPercent, 100)}%` }}
            />
          </div>
          {isNearLimit && (
            <p className="mt-1 text-xs text-orange-600">
              Você usou {Math.round(leadsPercent)}% do limite mensal.{" "}
              <button type="button" onClick={onUpgrade} className="underline font-medium">
                Fazer upgrade
              </button>
            </p>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 gap-2 text-sm sm:grid-cols-2">
        {FEATURE_LABELS.map(({ key, label }) => {
          const on = planHasFeature(subscription.features_enabled, key);
          return (
            <div key={key} className="flex items-center gap-2">
              <span className={on ? "text-emerald-600" : "text-slate-300"}>{on ? "✓" : "✗"}</span>
              <span className={on ? "text-slate-800" : "text-slate-400"}>{label}</span>
            </div>
          );
        })}
      </div>

      <p className="text-sm text-slate-500">
        {subscription.cancel_at_period_end
          ? `Cancelamento agendado para ${formatDate(subscription.current_period_end)}`
          : `Próxima cobrança em ${formatDate(subscription.current_period_end)}`}
      </p>

      <div className="flex flex-wrap gap-3">
        {!readOnly && subscription.plan_name !== "Enterprise" && (
          <Button type="button" onClick={onUpgrade}>
            Fazer upgrade
          </Button>
        )}
        {!readOnly && !subscription.cancel_at_period_end && (
          <Button type="button" variant="destructive" onClick={onCancel}>
            Cancelar plano
          </Button>
        )}
      </div>
    </div>
  );
}
