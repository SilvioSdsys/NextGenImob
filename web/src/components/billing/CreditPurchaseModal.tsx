import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type { CreditType } from "@/types/billing";
import { Dialog } from "@/components/ui/Dialog";
import { Button } from "@/components/ui/Button";

const PACKAGES: Record<CreditType, number[]> = {
  whatsapp: [100, 500, 2000],
  serasa: [10, 50, 200],
  signature: [5, 20, 100],
  ocr: [20, 100, 500],
  ai: [50, 200, 1000],
};

const LABELS: Record<CreditType, string> = {
  whatsapp: "WhatsApp",
  serasa: "Serasa",
  signature: "Assinatura digital",
  ocr: "OCR",
  ai: "IA",
};

interface CreditPurchaseModalProps {
  creditType: CreditType | null;
  onClose: () => void;
}

export function CreditPurchaseModal({ creditType, onClose }: CreditPurchaseModalProps) {
  const queryClient = useQueryClient();
  const open = creditType != null;

  const mutation = useMutation({
    mutationFn: (amount: number) => {
      if (creditType == null) throw new Error("creditType ausente");
      return api.post<{ message?: string; new_balance?: number; mock?: boolean }>("/billing/credits/purchase", {
        credit_type: creditType,
        amount,
      });
    },
    onSuccess: (res) => {
      toast.success(res.data.message ?? "Créditos adicionados.");
      void queryClient.invalidateQueries({ queryKey: ["billing", "credits"] });
      void queryClient.invalidateQueries({ queryKey: ["billing", "credits", "history"] });
      void queryClient.invalidateQueries({ queryKey: ["billing", "tenant-billing-status"] });
      onClose();
    },
    onError: () => toast.error("Não foi possível concluir a compra."),
  });

  if (!creditType) return null;

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()} title={`Comprar créditos — ${LABELS[creditType]}`}>
      <p className="mb-3 text-sm text-slate-600">Escolha o pacote (modo dev credita na hora).</p>
      <div className="flex flex-wrap gap-2">
        {PACKAGES[creditType].map((amt) => (
          <Button
            key={amt}
            type="button"
            variant="outline"
            disabled={mutation.isPending}
            onClick={() => mutation.mutate(amt)}
          >
            +{amt}
          </Button>
        ))}
      </div>
      <div className="mt-4 flex justify-end">
        <Button type="button" variant="ghost" onClick={onClose}>
          Cancelar
        </Button>
      </div>
    </Dialog>
  );
}
