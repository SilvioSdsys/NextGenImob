const SENTIMENT_CONFIG: Record<
  string,
  { label: string; color: string; icon: string }
> = {
  very_positive: { label: "Muito positivo", color: "bg-green-100 text-green-800", icon: "😊" },
  positive: { label: "Positivo", color: "bg-emerald-50 text-emerald-700", icon: "🙂" },
  neutral: { label: "Neutro", color: "bg-gray-100 text-gray-600", icon: "😐" },
  negative: { label: "Em risco", color: "bg-orange-100 text-orange-700", icon: "⚠️" },
  very_negative: { label: "Risco alto", color: "bg-red-100 text-red-800", icon: "🚨" },
};

export function SentimentBadge({ sentiment }: { sentiment: string | null | undefined }) {
  if (!sentiment) return null;
  const config = SENTIMENT_CONFIG[sentiment];
  if (!config) return null;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${config.color}`}
    >
      {config.icon} {config.label}
    </span>
  );
}
