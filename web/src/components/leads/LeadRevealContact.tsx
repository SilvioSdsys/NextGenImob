import { useEffect, useState } from "react";
import { Eye, Loader2 } from "lucide-react";
import { calcRevealSecondsLeft } from "../../lib/leads-utils";
import type { LeadReveal } from "../../types/leads";

interface LeadRevealContactProps {
  type: "phone" | "email";
  maskedLabel: string;
  reveal: LeadReveal | null;
  onReveal: () => void;
  loading: boolean;
}

export function LeadRevealContact({
  type,
  maskedLabel,
  reveal,
  onReveal,
  loading,
}: LeadRevealContactProps) {
  const [secondsLeft, setSecondsLeft] = useState(0);

  useEffect(() => {
    if (!reveal || !reveal.expires_at) return;
    const update = () => setSecondsLeft(calcRevealSecondsLeft(reveal!.expires_at));
    update();
    const id = setInterval(update, 1000);
    return () => clearInterval(id);
  }, [reveal?.expires_at, reveal]);

  const isRevealed = reveal != null && secondsLeft > 0;
  const value = type === "phone" ? reveal?.phone : reveal?.email;

  if (loading) {
    return (
      <span className="inline-flex items-center gap-1 text-sm text-slate-500">
        <Loader2 className="h-4 w-4 animate-spin" /> Carregando...
      </span>
    );
  }

  if (isRevealed && value) {
    return (
      <div className="flex items-center gap-2">
        <span className="text-sm">{value}</span>
        <span className="rounded bg-slate-100 px-2 py-0.5 text-xs" title="Expira em 30s">
          ⏱ {secondsLeft}s
        </span>
        <div
          className="h-1 flex-1 max-w-[80px] rounded-full bg-slate-200"
          style={{ width: `${(secondsLeft / 30) * 100}%` }}
        />
      </div>
    );
  }

  return (
    <span className="inline-flex items-center gap-2">
      <span className="text-sm text-slate-600">{maskedLabel || "—"}</span>
      <button
        type="button"
        onClick={onReveal}
        className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-2 py-1 text-sm hover:bg-slate-50"
        aria-label="Revelar contato"
      >
        <Eye className="h-4 w-4" /> Revelar
      </button>
    </span>
  );
}
