import { useQuery } from "@tanstack/react-query";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/lib/api";
import type { ForecastResponse } from "@/types/ai";

const CONFIDENCE_CONFIG = {
  high: { label: "Alta confiança", color: "text-green-700", badge: "bg-green-100" },
  medium: { label: "Média confiança", color: "text-yellow-800", badge: "bg-yellow-100" },
  low: { label: "Baixa confiança", color: "text-orange-700", badge: "bg-orange-100" },
} as const;

const BRL = (v: number) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 }).format(v);

interface ForecastCardProps {
  period?: string;
  developmentId?: number;
}

export function ForecastCard({ period = "30d", developmentId }: ForecastCardProps) {
  const params = new URLSearchParams({ period });
  if (developmentId != null) params.append("development_id", String(developmentId));

  const { data, isLoading, isError } = useQuery({
    queryKey: ["analytics", "forecast", period, developmentId ?? "all"],
    queryFn: () => api.get<ForecastResponse>(`/analytics/forecast?${params}`).then((r) => r.data),
    staleTime: 300_000,
    retry: false,
  });

  if (isLoading) {
    return <div className="h-64 animate-pulse rounded-xl border border-slate-200 bg-slate-50" />;
  }

  if (isError || !data) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-500">
        Forecast indisponível (permissão analytics ou plano sem IA).
      </div>
    );
  }

  const conf = CONFIDENCE_CONFIG[data.confidence];
  const chartData = (data.weekly_forecast ?? []).map((w) => ({
    ...w,
    label: w.ds.length >= 10 ? w.ds.slice(5) : w.ds,
  }));

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h3 className="font-semibold text-slate-900">Forecast de vendas (~90 dias)</h3>
          <p className="mt-1 text-2xl font-bold text-slate-900">{BRL(data.forecast_vgv_90d)}</p>
          <p className="text-xs text-slate-500">VGV estimado (soma semanal prevista)</p>
        </div>
        <div className="text-left sm:text-right">
          <span className={`inline-block rounded-full px-2 py-1 text-xs font-medium ${conf.badge} ${conf.color}`}>
            {conf.label}
          </span>
          <p className="mt-2 text-xs text-slate-500">
            {data.modelo_usado === "prophet" ? "📈 Prophet ML" : "📊 Regressão linear"}
            {" · "}
            {data.data_points} semanas de histórico
          </p>
        </div>
      </div>

      {chartData.length > 0 ? (
        <div className="h-[200px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" className="stroke-slate-200" />
              <XAxis dataKey="label" tick={{ fontSize: 10 }} />
              <YAxis
                tick={{ fontSize: 10 }}
                tickFormatter={(v: number) => `${(v / 1000).toFixed(0)}k`}
                width={40}
              />
              <Tooltip
                formatter={(v) => [typeof v === "number" ? BRL(v) : String(v ?? ""), ""]}
                labelFormatter={(l) => `Semana ${l}`}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Line
                type="monotone"
                dataKey="yhat_upper"
                name="Limite sup. (80%)"
                stroke="#93c5fd"
                strokeWidth={1}
                strokeDasharray="4 4"
                dot={false}
              />
              <Line
                type="monotone"
                dataKey="yhat_lower"
                name="Limite inf. (80%)"
                stroke="#93c5fd"
                strokeWidth={1}
                strokeDasharray="4 4"
                dot={false}
              />
              <Line type="monotone" dataKey="yhat" name="Previsto" stroke="#2563eb" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <p className="py-8 text-center text-sm text-slate-400">
          {data.message ?? "Dados insuficientes para gráfico."}
        </p>
      )}
    </div>
  );
}
