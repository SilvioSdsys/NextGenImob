import type { GlobalMetrics } from "@/types/billing";

interface MRRMetricsPanelProps {
  metrics: GlobalMetrics;
}

function MetricCard({
  title,
  value,
  subtitle,
  highlight,
}: {
  title: string;
  value: string | number;
  subtitle?: string;
  highlight?: boolean;
}) {
  return (
    <div
      className={`rounded-xl border p-4 ${
        highlight ? "border-blue-200 bg-blue-50/80" : "border-slate-200 bg-white"
      }`}
    >
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{title}</p>
      <p className="mt-1 text-2xl font-bold text-slate-900">{value}</p>
      {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
    </div>
  );
}

export function MRRMetricsPanel({ metrics }: MRRMetricsPanelProps) {
  const pastDueTotal = metrics.tenants_past_due + metrics.tenants_grace_period;
  const churnPct = `${metrics.churn_rate_30d.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <MetricCard
          title="MRR"
          value={metrics.mrr_brl.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
          subtitle="Receita mensal recorrente"
          highlight
        />
        <MetricCard
          title="Tenants ativos"
          value={metrics.tenants_active}
          subtitle={`+${metrics.tenants_new_30d} novos (30d)`}
        />
        <MetricCard
          title="Churn (30d)"
          value={churnPct}
          subtitle={`${metrics.tenants_churned_30d} cancelamentos`}
        />
        <MetricCard
          title="Inadimplentes"
          value={pastDueTotal}
          subtitle={`${metrics.tenants_suspended} suspensos`}
        />
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <h3 className="mb-3 text-sm font-medium text-slate-800">Distribuição por plano</h3>
        <div className="flex flex-wrap gap-6">
          {Object.entries(metrics.plan_distribution).map(([plan, count]) => (
            <div key={plan} className="text-center">
              <p className="text-2xl font-bold text-slate-900">{count}</p>
              <p className="text-sm text-slate-500">{plan}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
