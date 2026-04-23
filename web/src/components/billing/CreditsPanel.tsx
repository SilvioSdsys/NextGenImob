import type { CreditBalanceResponse, CreditType } from "@/types/billing";
import { Button } from "@/components/ui/Button";

interface CreditsPanelProps {
  credits: CreditBalanceResponse;
  onPurchase: (creditType: CreditType) => void;
  readOnly: boolean;
}

const CREDIT_CONFIG: Record<
  CreditType,
  { label: string; icon: string; lowThreshold: number; unit: string }
> = {
  whatsapp: { label: "WhatsApp", icon: "💬", lowThreshold: 20, unit: "msgs" },
  serasa: { label: "Serasa", icon: "📊", lowThreshold: 5, unit: "consultas" },
  signature: { label: "Assinatura", icon: "✍️", lowThreshold: 2, unit: "envelopes" },
  ocr: { label: "OCR", icon: "📄", lowThreshold: 10, unit: "docs" },
  ai: { label: "IA", icon: "🤖", lowThreshold: 20, unit: "análises" },
};

const ORDER: CreditType[] = ["whatsapp", "serasa", "signature", "ocr", "ai"];

export function CreditsPanel({ credits, onPurchase, readOnly }: CreditsPanelProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h3 className="mb-4 font-semibold text-slate-900">Créditos pay-per-use</h3>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {ORDER.map((type) => {
          const config = CREDIT_CONFIG[type];
          const key = `${type}_credits` as keyof CreditBalanceResponse;
          const balance = credits[key] as number;
          const isLow = balance <= config.lowThreshold;
          return (
            <div
              key={type}
              className={`rounded-lg border p-4 ${isLow ? "border-orange-300 bg-orange-50" : "border-slate-200 bg-slate-50/50"}`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-lg">{config.icon}</span>
                  <p className="text-sm font-medium text-slate-800">{config.label}</p>
                  <p className={`text-2xl font-bold ${isLow ? "text-orange-600" : "text-slate-900"}`}>{balance}</p>
                  <p className="text-xs text-slate-500">{config.unit}</p>
                </div>
                {isLow && (
                  <span className="rounded-full bg-orange-100 px-2 py-0.5 text-xs font-medium text-orange-800">
                    Baixo
                  </span>
                )}
              </div>
              {!readOnly && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="mt-3 w-full"
                  onClick={() => onPurchase(type)}
                >
                  + Comprar
                </Button>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
