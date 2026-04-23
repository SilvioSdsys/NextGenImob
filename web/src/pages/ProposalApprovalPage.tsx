/**
 * Tela do gerente/admin para aprovar ou rejeitar propostas.
 * Rota: /proposals/approval
 */
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import {
  type PaginatedProposals,
  type Proposal,
  PROPOSAL_STATUS_LABELS,
  PROPOSAL_STATUS_COLORS,
} from "@/types/proposal";
import { useAuthStore } from "@/store/auth";

const BRL = (v: number) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(
    v
  );

export default function ProposalApprovalPage() {
  const [proposals, setProposals] = useState<Proposal[]>([]);
  const [loading, setLoading] = useState(true);
  const [rejectingId, setRejectingId] = useState<number | null>(null);
  const [rejectionReason, setRejectionReason] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("pending_approval");
  const canApprove = useAuthStore((s) => s.hasPermission("proposals:approve"));
  const canReject = useAuthStore((s) => s.hasPermission("proposals:reject"));
  const navigate = useNavigate();

  const fetchProposals = async (status: string) => {
    setLoading(true);
    try {
      const res = await api.get<PaginatedProposals | Proposal[]>(`/proposals/?status=${status}`);
      setProposals(Array.isArray(res.data) ? res.data : (res.data.items ?? []));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProposals(statusFilter);
  }, [statusFilter]);

  const handleApprove = async (proposalId: number) => {
    try {
      await api.post(`/proposals/${proposalId}/approve`);
      setProposals((prev) => prev.filter((p) => p.id !== proposalId));
    } catch (err: unknown) {
      const ax = err as { response?: { data?: { detail?: { error?: string } } } };
      alert(ax.response?.data?.detail?.error ?? "Erro ao aprovar");
    }
  };

  const handleReject = async (proposalId: number) => {
    if (!rejectionReason.trim()) {
      alert("Motivo de rejeição é obrigatório.");
      return;
    }
    try {
      await api.post(`/proposals/${proposalId}/reject`, {
        rejection_reason: rejectionReason,
      });
      setProposals((prev) => prev.filter((p) => p.id !== proposalId));
      setRejectingId(null);
      setRejectionReason("");
    } catch (err: unknown) {
      const ax = err as { response?: { data?: { detail?: { error?: string } } } };
      alert(ax.response?.data?.detail?.error ?? "Erro ao rejeitar");
    }
  };

  if (loading) {
    return (
      <div className="p-8 text-center">Carregando propostas...</div>
    );
  }

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold mb-2">Aprovação de Propostas</h1>
      <div className="mb-4 flex flex-col gap-2">
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setStatusFilter("pending_approval")}
            className={`text-sm px-3 py-1 rounded-full border transition-colors ${
              statusFilter === "pending_approval"
                ? "bg-yellow-500 text-white border-yellow-500"
                : "border-gray-300 text-gray-600 hover:bg-gray-50"
            }`}
          >
            Aguardando Aprovação
          </button>
          <button
            type="button"
            onClick={() => setStatusFilter("approved")}
            className={`text-sm px-3 py-1 rounded-full border transition-colors ${
              statusFilter === "approved"
                ? "bg-green-500 text-white border-green-500"
                : "border-gray-300 text-gray-600 hover:bg-gray-50"
            }`}
          >
            Aprovadas
          </button>
        </div>
        <p className="text-muted-foreground">
          {proposals.length} proposta(s) no filtro atual
        </p>
      </div>

      {proposals.length === 0 && (
        <div className="text-center text-muted-foreground py-12">
          Nenhuma proposta encontrada para o filtro selecionado.
        </div>
      )}

      <div className="space-y-4">
        {proposals.map((proposal) => (
          <div
            key={proposal.id}
            className="border rounded-lg p-4 bg-white"
          >
            <div className="flex justify-between items-start mb-3">
              <div>
                <div className="font-semibold">
                  {proposal.development_name} — Unidade {proposal.unit_number}
                </div>
                <div className="text-sm text-muted-foreground">
                  {proposal.lead_name != null && proposal.lead_name !== ""
                    ? proposal.lead_name
                    : `Lead #${proposal.lead_id}`}
                  {" · "}
                  {proposal.broker_name != null && proposal.broker_name !== ""
                    ? proposal.broker_name
                    : `Corretor #${proposal.broker_id}`}
                </div>
              </div>
              <span
                className="text-xs px-2 py-1 rounded-full text-white"
                style={{
                  backgroundColor:
                    PROPOSAL_STATUS_COLORS[proposal.status as keyof typeof PROPOSAL_STATUS_COLORS],
                }}
              >
                {PROPOSAL_STATUS_LABELS[proposal.status as keyof typeof PROPOSAL_STATUS_LABELS]}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 text-sm mb-4">
              <div>
                <span className="text-muted-foreground">Total da proposta</span>
                <p className="font-semibold">{BRL(proposal.total_value)}</p>
              </div>
              <div>
                <span className="text-muted-foreground">
                  Desconto solicitado
                </span>
                <p className="font-semibold text-yellow-700">
                  {proposal.discount_percent}% = {BRL(proposal.discount_value)}
                </p>
              </div>
              <div>
                <span className="text-muted-foreground">Entrada</span>
                <p className="font-medium">
                  {proposal.entry_percent}% = {BRL(proposal.entry_value)}
                </p>
              </div>
              <div>
                <span className="text-muted-foreground">Parcelas</span>
                <p className="font-medium">
                  {proposal.monthly_installments}x de{" "}
                  {BRL(proposal.monthly_value)}
                </p>
              </div>
            </div>

            {proposal.notes && (
              <div className="text-xs text-muted-foreground bg-zinc-50 rounded p-2 mb-3">
                Nota: {proposal.notes}
              </div>
            )}

            {rejectingId === proposal.id && (
              <div className="mb-3">
                <textarea
                  placeholder="Motivo da rejeição (obrigatório)"
                  rows={2}
                  value={rejectionReason}
                  onChange={(e) => setRejectionReason(e.target.value)}
                  className="w-full border border-red-300 rounded px-2 py-1 text-sm resize-none"
                  autoFocus
                />
              </div>
            )}

            <div className="flex gap-2">
              {canApprove && rejectingId !== proposal.id && (
                <button
                  type="button"
                  onClick={() => handleApprove(proposal.id)}
                  className="flex-1 bg-green-600 text-white rounded py-2 text-sm hover:bg-green-700 transition-colors"
                >
                  ✓ Aprovar
                </button>
              )}

              {canReject &&
                (rejectingId === proposal.id ? (
                  <>
                    <button
                      type="button"
                      onClick={() => handleReject(proposal.id)}
                      className="flex-1 bg-red-600 text-white rounded py-2 text-sm hover:bg-red-700 transition-colors"
                    >
                      Confirmar Rejeição
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setRejectingId(null);
                        setRejectionReason("");
                      }}
                      className="px-3 border rounded py-2 text-sm hover:bg-zinc-50"
                    >
                      Cancelar
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    onClick={() => setRejectingId(proposal.id)}
                    className="flex-1 border border-red-500 text-red-500 rounded py-2 text-sm hover:bg-red-50 transition-colors"
                  >
                    ✕ Rejeitar
                  </button>
                ))}

              {proposal.status === "approved" && (
                <button
                  type="button"
                  onClick={() => navigate(`/proposals/${proposal.id}/contract`)}
                  className="flex-1 border border-green-500 text-green-600 rounded py-2 text-sm hover:bg-green-50 transition-colors"
                >
                  📄 Ver Contrato
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
