import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import { api } from "@/lib/api";
import type { SentimentSummaryResponse } from "@/types/ai";
import { SentimentBadge } from "@/components/leads/SentimentBadge";

const SENTIMENT_COLORS: Record<string, string> = {
  very_positive: "#22c55e",
  positive: "#86efac",
  neutral: "#d1d5db",
  negative: "#fb923c",
  very_negative: "#ef4444",
};

const SENTIMENT_LABELS: Record<string, string> = {
  very_positive: "Muito positivo",
  positive: "Positivo",
  neutral: "Neutro",
  negative: "Em risco",
  very_negative: "Risco alto",
};

interface SentimentPanelProps {
  period?: string;
}

export function SentimentPanel({ period = "30d" }: SentimentPanelProps) {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["ai", "sentiment-summary", period],
    queryFn: () =>
      api.get<SentimentSummaryResponse>(`/ai/analytics/sentiment-summary?period=${period}`).then((r) => r.data),
    staleTime: 60_000,
    retry: false,
  });

  if (isLoading) {
    return (
      <div className="h-48 animate-pulse rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-500">
        Carregando resumo de sentimento…
      </div>
    );
  }

  if (isError || !data) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-500">
        Resumo de sentimento indisponível (plano Enterprise + permissão de analytics).
      </div>
    );
  }

  const pieData = Object.entries(data.distribution)
    .filter(([, count]) => count > 0)
    .map(([sentiment, count]) => ({
      name: SENTIMENT_LABELS[sentiment] ?? sentiment,
      value: count,
      color: SENTIMENT_COLORS[sentiment] ?? "#94a3b8",
      key: sentiment,
    }));

  const atRiskCount =
    (data.distribution["negative"] ?? 0) + (data.distribution["very_negative"] ?? 0);

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Sentimento dos leads</h3>
          <p className="text-xs text-slate-500">Período: {data.period}</p>
        </div>
        {atRiskCount > 0 && (
          <span className="rounded-full bg-red-100 px-2 py-1 text-xs font-medium text-red-700">
            ⚠️ {atRiskCount} em risco
          </span>
        )}
      </div>

      <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <div className="mx-auto h-40 w-40 shrink-0 sm:mx-0">
          {pieData.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={28} outerRadius={56}>
                  {pieData.map((entry, index) => (
                    <Cell key={entry.key ?? index} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip formatter={(value) => [typeof value === "number" ? value : 0, "análises"]} />
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <p className="flex h-full items-center justify-center text-center text-sm text-slate-500">
              Sem dados ainda.
            </p>
          )}
        </div>

        <div className="min-w-0 flex-1 space-y-2">
          {pieData.length === 0 && <span className="text-sm text-slate-500">Sem dados ainda.</span>}
          {pieData.map((entry) => (
            <div key={entry.key} className="flex items-center gap-2 text-sm">
              <span className="h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: entry.color }} />
              <SentimentBadge sentiment={entry.key} />
              <span className="ml-auto font-medium text-slate-800">{entry.value}</span>
            </div>
          ))}
        </div>
      </div>

      {data.at_risk_leads.length > 0 && (
        <div className="mt-6 border-t border-slate-100 pt-4">
          <p className="mb-2 text-xs text-slate-500">Leads que precisam de atenção:</p>
          <ul className="space-y-2">
            {data.at_risk_leads.slice(0, 8).map((row) => (
              <li key={`${row.lead_id}-${row.summary}`} className="flex gap-2 text-sm text-slate-600">
                <span className="text-orange-500">⚠️</span>
                <span className="min-w-0 flex-1">{row.summary ?? `Lead #${row.lead_id}`}</span>
                <Link to="/leads" className="shrink-0 text-blue-600 underline">
                  Ver
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
