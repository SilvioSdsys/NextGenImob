/**
 * FinancialCalculator — Calculadora de fluxo financeiro no Sheet do SalesMap.
 * Cálculo em tempo real; validação definitiva no backend ao submeter.
 */
import { useMemo, useState, useCallback, useEffect } from "react";
import { jsPDF } from "jspdf";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { useFinancialCalc } from "@/hooks/useFinancialCalc";
import type { Unit, Development } from "@/types/inventory";
import type { Lead } from "@/types/leads";
import type { ProposalFormValues, ValidationError } from "@/types/proposal";
import { PROPOSAL_STATUS_LABELS } from "@/types/proposal";
import BalloonScheduler from "./BalloonScheduler";
import { LeadSelectorModal } from "./LeadSelectorModal";
import { useAuthStore } from "@/store/auth";

const BRL = (value: number) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(
    value
  );

interface Props {
  unit: Unit;
  development: Development;
  /** Lead pré-preenchido (ex.: vindo do detalhe do lead ou ?lead_id= na URL). */
  initialLead?: { id: number; name: string };
  onProposalCreated?: (proposalId: number) => void;
}

export default function FinancialCalculator({
  unit,
  development,
  initialLead,
  onProposalCreated,
}: Props) {
  const [form, setForm] = useState<ProposalFormValues>({
    entry_percent: Number(development.min_entry_percent),
    monthly_installments: 60,
    balloon_schedule: [],
    keys_value: 0,
    discount_percent: 0,
    notes: "",
  });

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [serverErrors, setServerErrors] = useState<ValidationError[]>([]);
  const [submitSuccess, setSubmitSuccess] = useState<string | null>(null);
  const [selectedLead, setSelectedLead] = useState<{
    id: number;
    name: string;
  } | null>(null);
  const [showLeadSelector, setShowLeadSelector] = useState(false);

  useEffect(() => {
    if (initialLead) {
      setSelectedLead({ id: initialLead.id, name: initialLead.name });
    }
  }, [initialLead?.id, initialLead?.name]);

  const calc = useFinancialCalc({
    unitPrice: Number(unit.current_price),
    entryPercent: form.entry_percent,
    monthlyInstallments: form.monthly_installments,
    balloonSchedule: form.balloon_schedule,
    keysValue: form.keys_value,
    discountPercent: form.discount_percent,
  });

  const userId = useAuthStore((s) => s.user?.user_id);
  const userCanApproveProposals = useAuthStore((s) =>
    s.hasPermission("proposals:approve")
  );
  const userIsAdmin = useAuthStore((s) =>
    s.hasPermission("inventory:manage_price")
  );
  const canOverrideReserved = useAuthStore((s) =>
    s.hasPermission("inventory:release") || s.hasPermission("inventory:manage_price")
  );

  const maxDiscount = Number(development.max_discount_percent);
  const minEntry = Number(development.min_entry_percent);

  const entryPercent = form.entry_percent;
  const installments = form.monthly_installments;

  const isEntryBelowMin = entryPercent < minEntry;
  const isDiscountAboveLimit = form.discount_percent > maxDiscount;
  const needsApproval = isDiscountAboveLimit && !userCanApproveProposals;

  const canSendProposal = useMemo(() => {
    // Corretor: entrada abaixo do mínimo bloqueia envio. Gerente/Admin: podem enviar.
    if (entryPercent < minEntry && !userCanApproveProposals) return false;
    if (installments <= 0) return false;

    // Apenas unidades disponíveis ou reservadas.
    if (!["available", "reserved"].includes(unit.status)) return false;

    // Se for reservada, tentamos validar “por este usuário” quando houver reserved_by.
    if (unit.status === "reserved") {
      if (unit.reserved_by != null) {
        if (unit.reserved_by === userId) return true;
        // Admin/gerente pode enviar proposta mesmo com reserva de outro corretor
        if (canOverrideReserved) return true;
        return false; // não é o reservante e não temos override
      }
      return true; // reserved_by não veio, então não bloqueamos
    }

    return true;
  }, [
    entryPercent,
    installments,
    unit.status,
    unit.reserved_by,
    userId,
    minEntry,
    canOverrideReserved,
    userCanApproveProposals,
  ]);

  const isReservedByOther =
    unit.status === "reserved" &&
    unit.reserved_by != null &&
    userId != null &&
    unit.reserved_by !== userId &&
    !canOverrideReserved;

  const frontendWarnings: string[] = [];
  if (!calc.isConsistent && calc.consistencyDiff > 1) {
    frontendWarnings.push(
      `Inconsistência de ${BRL(calc.consistencyDiff)} — verifique os valores`
    );
  }

  const handleSubmit = useCallback(async () => {
    if (!canSendProposal) {
      toast.warning("Não foi possível enviar. Revise os campos da proposta.");
      return;
    }
    if (!selectedLead) {
      setShowLeadSelector(true);
      return;
    }
    setIsSubmitting(true);
    setServerErrors([]);
    setSubmitSuccess(null);

    try {
      const response = await api.post("/proposals/", {
        lead_id: selectedLead.id,
        unit_id: unit.id,
        entry_value: calc.entryValue,
        entry_percent: entryPercent,
        monthly_installments: form.monthly_installments,
        monthly_value: calc.monthlyValue,
        balloon_schedule: form.balloon_schedule,
        keys_value: form.keys_value || null,
        total_value: calc.finalPrice,
        discount_percent: form.discount_percent,
        notes: form.notes || null,
      });

      const proposal = response.data;
      const statusLabel =
        PROPOSAL_STATUS_LABELS[proposal.status as keyof typeof PROPOSAL_STATUS_LABELS];

      setSubmitSuccess(`Proposta criada! Status: ${statusLabel}`);
      if (proposal.status === "pending_approval") {
        toast.warning(
          userCanApproveProposals && !userIsAdmin
            ? "Proposta enviada para aprovação do administrador"
            : "Proposta enviada para aprovação do gerente"
        );
      } else {
        toast.success("Proposta criada com sucesso!");
      }
      onProposalCreated?.(proposal.id);
    } catch (err: unknown) {
      const ax = err as { response?: { data?: { detail?: unknown } } };
      const detail = ax.response?.data?.detail;
      if (Array.isArray(detail)) {
        setServerErrors(detail as ValidationError[]);
        const first = detail[0] as ValidationError | undefined;
        if (first?.error === "entry_below_minimum" && first.min_percent != null) {
          toast.error(`Entrada mínima: ${first.min_percent}%`);
        } else {
          toast.error("Dados inválidos. Verifique os campos.");
        }
      } else if (detail && typeof detail === "object") {
        const validationError = detail as ValidationError & {
          message?: string;
        };
        setServerErrors([validationError]);
        if (validationError.error === "lead_not_found") {
          toast.error(
            validationError.message ??
              "Lead não encontrado ou não pertence ao seu tenant."
          );
        } else if (validationError.error === "lead_not_owned") {
          toast.error(
            validationError.message ??
              "Você só pode criar propostas para seus próprios leads."
          );
        } else if (
          validationError.error === "entry_below_minimum" &&
          validationError.min_percent != null
        ) {
          toast.error(`Entrada mínima: ${validationError.min_percent}%`);
        } else {
          toast.error("Dados inválidos. Verifique os campos.");
        }
      } else {
        setServerErrors([
          { error: String(detail ?? "Erro desconhecido") },
        ]);
        toast.error("Erro ao enviar proposta. Tente novamente.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }, [
    canSendProposal,
    calc,
    entryPercent,
    form,
    selectedLead,
    onProposalCreated,
    unit,
    userCanApproveProposals,
    userIsAdmin,
  ]);

  const handleGeneratePDF = useCallback(() => {
    const doc = new jsPDF();
    const lineHeight = 8;
    let y = 20;

    const addLine = (text: string, bold = false) => {
      doc.setFont("helvetica", bold ? "bold" : "normal");
      doc.text(text, 20, y);
      y += lineHeight;
    };

    doc.setFontSize(18);
    addLine("Simulação Financeira", true);
    doc.setFontSize(12);
    y += 4;

    addLine(`Empreendimento: ${development.name}`);
    addLine(
      `Unidade: ${unit.unit_number} | ${unit.type} | ${unit.area_m2}m²`
    );
    addLine(`Preço de tabela: ${BRL(Number(unit.current_price))}`);
    y += 4;

    if (form.discount_percent > 0) {
      addLine(
        `Desconto: ${form.discount_percent}% (${BRL(calc.discountValue)})`
      );
      addLine(`Preço final: ${BRL(calc.finalPrice)}`, true);
      y += 4;
    }

    addLine("Fluxo de Pagamento", true);
    addLine(`Entrada (${form.entry_percent}%): ${BRL(calc.entryValue)}`);
    addLine(
      `Parcelas: ${form.monthly_installments}x de ${BRL(calc.monthlyValue)}`
    );

    if (form.balloon_schedule.length > 0) {
      y += 4;
      addLine("Balões:", true);
      form.balloon_schedule.forEach((b) => {
        addLine(`  ${b.date}: ${BRL(b.value)}`);
      });
    }

    if (form.keys_value > 0) {
      addLine(`Valor das chaves: ${BRL(form.keys_value)}`);
    }

    y += 4;
    addLine(`TOTAL: ${BRL(calc.finalPrice)}`, true);

    doc.setFontSize(9);
    doc.setTextColor(150);
    doc.text(
      `Simulação gerada em ${new Date().toLocaleDateString("pt-BR")} — sujeita a aprovação`,
      20,
      280
    );

    doc.save(`simulacao_${unit.unit_number}_${development.name}.pdf`);
  }, [form, calc, unit, development]);

  return (
    <div className="space-y-4 text-sm">
      <div className="font-semibold text-base border-b pb-2">
        Calculadora Financeira
      </div>

      <div className="bg-zinc-50 rounded p-3 space-y-1">
        <div className="flex justify-between">
          <span className="text-muted-foreground">Preço de tabela</span>
          <span className="font-medium">
            {BRL(Number(unit.current_price))}
          </span>
        </div>
        {form.discount_percent > 0 && (
          <>
            <div className="flex justify-between text-red-600">
              <span>Desconto ({form.discount_percent}%)</span>
              <span>- {BRL(calc.discountValue)}</span>
            </div>
            <div className="flex justify-between font-bold text-green-700 border-t pt-1">
              <span>Preço final</span>
              <span>{BRL(calc.finalPrice)}</span>
            </div>
          </>
        )}
      </div>

      <div>
        <label className="text-xs text-muted-foreground">
          Desconto (%) — limite: {maxDiscount}%
        </label>
        <input
          type="number"
          min={0}
          max={50}
          step={0.5}
          value={form.discount_percent}
          onChange={(e) =>
            setForm((f) => ({
              ...f,
              discount_percent: Number(e.target.value),
            }))
          }
          className={`w-full border rounded px-2 py-1 mt-0.5 ${
            isDiscountAboveLimit ? "border-yellow-400 bg-yellow-50" : ""
          }`}
        />
      </div>

      <div>
        <label className="text-xs text-muted-foreground">
          Entrada (%) — mínimo: {minEntry}%
        </label>
        <input
          type="number"
          min={0}
          max={100}
          step={1}
          value={form.entry_percent}
          onChange={(e) =>
            setForm((f) => ({ ...f, entry_percent: Number(e.target.value) }))
          }
          className={`w-full border rounded px-2 py-1 mt-0.5 ${
            isEntryBelowMin
              ? userCanApproveProposals
                ? "border-amber-400 bg-amber-50"
                : "border-red-400 bg-red-50"
              : ""
          }`}
        />
        <div className="text-xs text-muted-foreground mt-0.5">
          = {BRL(calc.entryValue)}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="text-xs text-muted-foreground">
            Nº de Parcelas
          </label>
          <input
            type="number"
            min={1}
            max={360}
            value={form.monthly_installments}
            onChange={(e) =>
              setForm((f) => ({
                ...f,
                monthly_installments: Number(e.target.value),
              }))
            }
            className="w-full border rounded px-2 py-1 mt-0.5"
          />
        </div>
        <div>
          <label className="text-xs text-muted-foreground">
            Valor da parcela
          </label>
          <div className="border rounded px-2 py-1 mt-0.5 bg-zinc-50 font-medium">
            {BRL(calc.monthlyValue)}
          </div>
        </div>
      </div>

      <BalloonScheduler
        value={form.balloon_schedule}
        onChange={(schedule) =>
          setForm((f) => ({ ...f, balloon_schedule: schedule }))
        }
      />

      <div>
        <label className="text-xs text-muted-foreground">
          Valor das chaves (R$)
        </label>
        <input
          type="number"
          min={0}
          value={form.keys_value}
          onChange={(e) =>
            setForm((f) => ({ ...f, keys_value: Number(e.target.value) }))
          }
          className="w-full border rounded px-2 py-1 mt-0.5"
        />
      </div>

      <div className="bg-blue-50 rounded p-3 space-y-1">
        <div className="font-semibold text-sm mb-1">Resumo do Fluxo</div>
        <div className="flex justify-between text-xs">
          <span>Entrada</span>
          <span>{BRL(calc.entryValue)}</span>
        </div>
        <div className="flex justify-between text-xs">
          <span>{form.monthly_installments}x parcelas</span>
          <span>
            {BRL(calc.monthlyValue * form.monthly_installments)}
          </span>
        </div>
        {calc.balloonTotal > 0 && (
          <div className="flex justify-between text-xs">
            <span>Balões</span>
            <span>{BRL(calc.balloonTotal)}</span>
          </div>
        )}
        {form.keys_value > 0 && (
          <div className="flex justify-between text-xs">
            <span>Chaves</span>
            <span>{BRL(form.keys_value)}</span>
          </div>
        )}
        <div className="flex justify-between font-bold text-sm border-t pt-1">
          <span>Total</span>
          <span>{BRL(calc.finalPrice)}</span>
        </div>
      </div>

      {frontendWarnings.map((w, i) => (
        <div
          key={i}
          className="text-xs text-yellow-700 bg-yellow-50 rounded p-2"
        >
          ⚠ {w}
        </div>
      ))}

      {serverErrors.map((e, i) => (
        <div
          key={i}
          className="text-xs text-red-700 bg-red-50 rounded p-2"
        >
          ✕ {e.error}
          {e.min_percent != null && ` — mínimo: ${e.min_percent}%`}
          {e.min_value != null && ` — mínimo: ${BRL(e.min_value)}`}
          {e.received_percent != null &&
            ` — recebido: ${e.received_percent}%`}
        </div>
      ))}

      {submitSuccess && (
        <div className="text-xs text-green-700 bg-green-50 rounded p-2">
          ✓ {submitSuccess}
        </div>
      )}

      <textarea
        placeholder="Observações (opcional)"
        rows={2}
        value={form.notes}
        onChange={(e) =>
          setForm((f) => ({ ...f, notes: e.target.value }))
        }
        className="w-full border rounded px-2 py-1 text-sm resize-none"
      />

      <div className="flex flex-col gap-2 mt-4">
        {selectedLead ? (
          <div className="flex items-center justify-between rounded bg-blue-50 px-3 py-2 text-sm">
            <span>
              Lead: <strong>{selectedLead.name}</strong>
            </span>
            <button
              type="button"
              onClick={() => setSelectedLead(null)}
              className="text-slate-500 hover:text-slate-800"
            >
              Trocar
            </button>
          </div>
        ) : (
          <p className="mb-1 text-center text-sm text-amber-600">
            ⚠️ Nenhum lead selecionado — clique em &quot;Enviar Proposta&quot; para
            escolher
          </p>
        )}

        <LeadSelectorModal
          open={showLeadSelector}
          onSelect={(lead: Lead) => {
            setSelectedLead({ id: lead.id, name: lead.name });
            setShowLeadSelector(false);
          }}
          onCancel={() => setShowLeadSelector(false)}
        />

        <button
          type="button"
          onClick={handleSubmit}
          disabled={!canSendProposal || isSubmitting}
          className="w-full bg-blue-600 text-white rounded py-2 text-sm hover:bg-blue-700 disabled:opacity-50 transition-colors"
        >
          {isSubmitting ? "Enviando..." : "📋 Enviar Proposta"}
        </button>

        {isEntryBelowMin && !userCanApproveProposals && (
          <p className="text-sm text-red-600 text-center">
            ⚠️ Entrada mínima: {minEntry}% (
            {BRL(calc.finalPrice * (minEntry / 100))}) — não é possível enviar abaixo
            deste valor
          </p>
        )}
        {isEntryBelowMin && userCanApproveProposals && !userIsAdmin && (
          <p className="text-sm text-amber-600 text-center">
            ⚠️ Entrada abaixo do mínimo — proposta será enviada para aprovação do
            administrador
          </p>
        )}
        {isEntryBelowMin && userIsAdmin && (
          <p className="text-sm text-blue-600 text-center">
            ℹ️ Entrada abaixo do mínimo padrão — será registrado no histórico
          </p>
        )}

        {needsApproval && (
          <p className="text-sm text-amber-600 text-center">
            ⚠️ Desconto acima do limite — proposta será enviada para aprovação do gerente
          </p>
        )}
        {isDiscountAboveLimit && userCanApproveProposals && (
          <p className="text-sm text-blue-600 text-center">
            ℹ️ Desconto acima do limite padrão — será registrado no histórico
          </p>
        )}

        {isReservedByOther && (
          <p className="text-sm text-amber-700 text-center">
            ⚠️ Unidade reservada por outro corretor. Não é possível enviar proposta.
          </p>
        )}

        <button
          type="button"
          onClick={handleGeneratePDF}
          className="w-full border border-blue-600 text-blue-600 rounded py-2 text-sm hover:bg-blue-50 transition-colors"
        >
          📄 Gerar PDF
        </button>
      </div>
    </div>
  );
}
