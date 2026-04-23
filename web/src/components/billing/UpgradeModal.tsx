import { Dialog } from "@/components/ui/Dialog";
import { Button } from "@/components/ui/Button";

const PLANS = ["Starter", "Professional", "Enterprise"] as const;

interface UpgradeModalProps {
  open: boolean;
  onClose: () => void;
  currentPlan: string;
  onSelectPlan: (planName: string) => void;
  isPending?: boolean;
}

export function UpgradeModal({ open, onClose, currentPlan, onSelectPlan, isPending }: UpgradeModalProps) {
  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()} title="Fazer upgrade de plano">
      <p className="mb-4 text-sm text-slate-600">Plano atual: {currentPlan}</p>
      <div className="flex flex-col gap-2">
        {PLANS.filter((p) => p !== currentPlan).length === 0 ? (
          <p className="text-sm text-slate-500">Não há outros planos para seleção.</p>
        ) : (
          PLANS.filter((p) => p !== currentPlan).map((plan) => (
            <Button
              key={plan}
              type="button"
              variant="outline"
              className="justify-between"
              disabled={isPending}
              onClick={() => onSelectPlan(plan)}
            >
              Migrar para {plan}
            </Button>
          ))
        )}
      </div>
      <div className="mt-4 flex justify-end">
        <Button type="button" variant="ghost" onClick={onClose}>
          Fechar
        </Button>
      </div>
    </Dialog>
  );
}
