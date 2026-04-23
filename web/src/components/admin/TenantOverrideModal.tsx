import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type { CreditType, TenantOverrideRequest } from "@/types/billing";
import { Dialog } from "@/components/ui/Dialog";
import { Button } from "@/components/ui/Button";

interface TenantOverrideModalProps {
  tenantId: number | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const PLAN_OPTIONS = ["Starter", "Professional", "Enterprise"] as const;
const CREDIT_TYPES: CreditType[] = ["whatsapp", "serasa", "signature", "ocr", "ai"];

export function TenantOverrideModal({ tenantId, open, onOpenChange }: TenantOverrideModalProps) {
  const queryClient = useQueryClient();
  const [action, setAction] = useState<TenantOverrideRequest["action"]>("extend_grace_period");
  const [reason, setReason] = useState("");
  const [graceDays, setGraceDays] = useState(5);
  const [addCreditType, setAddCreditType] = useState<CreditType>("whatsapp");
  const [addAmount, setAddAmount] = useState(100);
  const [planName, setPlanName] = useState<string>("Professional");

  useEffect(() => {
    if (!open) {
      setReason("");
      setAction("extend_grace_period");
      setGraceDays(5);
      setAddAmount(100);
    }
  }, [open, tenantId]);

  const buildParams = (): Record<string, unknown> => {
    switch (action) {
      case "extend_grace_period":
        return { days: graceDays };
      case "add_credits":
        return { credit_type: addCreditType, amount: addAmount };
      case "change_plan":
        return { plan_name: planName };
      case "reactivate":
        return {};
      default:
        return {};
    }
  };

  const mutation = useMutation({
    mutationFn: async () => {
      if (tenantId == null) throw new Error("tenantId ausente");
      const params = buildParams();
      const body = { action, params, reason } satisfies TenantOverrideRequest;
      const res = await api.post<unknown>(`/admin/tenants/${tenantId}/override`, body);
      return res.data;
    },
    onSuccess: () => {
      toast.success("Override aplicado.");
      void queryClient.invalidateQueries({ queryKey: ["admin", "tenants"] });
      void queryClient.invalidateQueries({ queryKey: ["admin", "metrics"] });
      onOpenChange(false);
    },
    onError: () => {
      toast.error("Falha ao aplicar override.");
    },
  });

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title={tenantId != null ? `Override — tenant #${tenantId}` : "Override"}
    >
      <div className="flex flex-col gap-4 text-sm text-slate-700">
        <label className="flex flex-col gap-1">
          <span className="font-medium">Ação</span>
          <select
            className="rounded-md border border-slate-200 px-2 py-2"
            value={action}
            onChange={(e) => setAction(e.target.value as TenantOverrideRequest["action"])}
          >
            <option value="extend_grace_period">Estender grace period</option>
            <option value="add_credits">Adicionar créditos</option>
            <option value="change_plan">Trocar plano</option>
            <option value="reactivate">Reativar conta</option>
          </select>
        </label>

        {action === "extend_grace_period" && (
          <label className="flex flex-col gap-1">
            <span className="font-medium">Dias adicionais</span>
            <input
              type="number"
              min={1}
              max={30}
              className="rounded-md border border-slate-200 px-2 py-2"
              value={graceDays}
              onChange={(e) => setGraceDays(Number(e.target.value) || 1)}
            />
          </label>
        )}

        {action === "add_credits" && (
          <div className="grid grid-cols-2 gap-3">
            <label className="flex flex-col gap-1">
              <span className="font-medium">Tipo</span>
              <select
                className="rounded-md border border-slate-200 px-2 py-2"
                value={addCreditType}
                onChange={(e) => setAddCreditType(e.target.value as CreditType)}
              >
                {CREDIT_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-medium">Quantidade</span>
              <input
                type="number"
                min={1}
                className="rounded-md border border-slate-200 px-2 py-2"
                value={addAmount}
                onChange={(e) => setAddAmount(Number(e.target.value) || 0)}
              />
            </label>
          </div>
        )}

        {action === "change_plan" && (
          <label className="flex flex-col gap-1">
            <span className="font-medium">Plano</span>
            <select
              className="rounded-md border border-slate-200 px-2 py-2"
              value={planName}
              onChange={(e) => setPlanName(e.target.value)}
            >
              {PLAN_OPTIONS.map((p) => (
                <option key={p} value={p}>
                  {p}
                </option>
              ))}
            </select>
          </label>
        )}

        <label className="flex flex-col gap-1">
          <span className="font-medium">Motivo (obrigatório — audit log)</span>
          <textarea
            className="min-h-[80px] rounded-md border border-slate-200 px-2 py-2"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Ex.: pagamento confirmado fora do Stripe…"
          />
        </label>

        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
            Cancelar
          </Button>
          <Button
            type="button"
            disabled={mutation.isPending || !reason.trim() || tenantId == null}
            onClick={() => mutation.mutate()}
          >
            {mutation.isPending ? "Aplicando…" : "Aplicar override"}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
