import type { CreditCheck } from "@/types/credit";
import { CREDIT_RISK_COLORS, CREDIT_RISK_LABELS } from "@/types/credit";

interface Props {
  credit: CreditCheck | null;
  onRequestCredit: () => void;
}

export default function CreditScoreCard({ credit, onRequestCredit }: Props) {
  return (
    <div className="border rounded-lg p-4 bg-white">
      <h2 className="font-semibold mb-3">Análise de Crédito</h2>
      {!credit && (
        <button
          type="button"
          onClick={onRequestCredit}
          className="text-sm bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700"
        >
          Consultar Score Serasa
        </button>
      )}
      {credit && (
        <div className="space-y-2">
          <div className="flex items-center gap-3">
            <span className="text-2xl font-bold">{credit.score ?? "—"}</span>
            {credit.risk_label && (
              <span
                className={`text-xs px-2 py-1 rounded-full font-medium ${
                  CREDIT_RISK_COLORS[credit.risk_label]
                }`}
              >
                Risco {CREDIT_RISK_LABELS[credit.risk_label]}
              </span>
            )}
            {credit.status === "processing" && (
              <span className="text-xs text-blue-500 animate-pulse">
                Consultando...
              </span>
            )}
          </div>
          {credit.consulted_at && (
            <p className="text-xs text-gray-400">
              Consultado em{" "}
              {new Date(credit.consulted_at).toLocaleString("pt-BR")}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
