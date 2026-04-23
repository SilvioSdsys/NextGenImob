import type { ScoreLabel } from "../../types/leads";

const TEMPERATURE_CONFIG: Record<
  ScoreLabel,
  { label: string; color: string; icon: string }
> = {
  cold: { label: "Frio", color: "bg-blue-100 text-blue-700", icon: "❄️" },
  warm: { label: "Morno", color: "bg-yellow-100 text-yellow-800", icon: "🌤️" },
  hot: { label: "Quente", color: "bg-orange-100 text-orange-700", icon: "🔥" },
  urgent: { label: "Urgente", color: "bg-red-100 text-red-800", icon: "⚡" },
};

export function TemperatureBadge({ temperature }: { temperature: string | null }) {
  if (!temperature) return null;
  const config = TEMPERATURE_CONFIG[temperature as ScoreLabel];
  if (!config) return null;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ${config.color}`}
    >
      {config.icon} {config.label}
    </span>
  );
}
