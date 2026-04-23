/**
 * Painel de fechamento digital: crédito, contrato, signatários.
 * URL: /proposals/:proposalId/contract
 */
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api from "@/lib/api";
import CreditScoreCard from "@/components/contracts/CreditScoreCard";
import ContractStatusCard from "@/components/contracts/ContractStatusCard";
import SignatoryList from "@/components/contracts/SignatoryList";
import { useAuthStore } from "@/store/auth";
import type { Contract } from "@/types/contract";
import type { CreditCheck } from "@/types/credit";

export default function ContractPage() {
  const { proposalId } = useParams<{ proposalId: string }>();
  const id = proposalId ? parseInt(proposalId, 10) : NaN;
  const [credit, setCredit] = useState<CreditCheck | null>(null);
  const [contract, setContract] = useState<Contract | null>(null);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState("");

  const canGenerate = useAuthStore((s) => s.hasPermission("contracts:generate"));
  const canSign = useAuthStore((s) => s.hasPermission("contracts:sign_request"));

  const fetchCredit = useCallback(async () => {
    if (!Number.isInteger(id)) return;
    try {
      const res = await api.get<CreditCheck | null>(
        `/credit/check/by-proposal/${id}`
      );
      setCredit(res.data ?? null);
    } catch {
      setCredit(null);
    }
  }, [id]);

  const fetchContract = useCallback(async () => {
    if (!Number.isInteger(id)) return;
    try {
      const res = await api.get<Contract | null>(
        `/contracts/by-proposal/${id}`
      );
      setContract(res.data ?? null);
    } catch {
      setContract(null);
    }
  }, [id]);

  useEffect(() => {
    fetchCredit();
    fetchContract();
  }, [fetchCredit, fetchContract]);

  useEffect(() => {
    if (!credit || credit.status !== "processing") return;
    const interval = setInterval(fetchCredit, 3000);
    return () => clearInterval(interval);
  }, [credit?.id, credit?.status, fetchCredit]);

  const handleRequestCredit = async () => {
    const cpf = prompt("Digite o CPF do comprador (apenas dígitos):");
    if (!cpf || cpf.replace(/\D/g, "").length !== 11) return;
    setError("");
    try {
      const res = await api.post<CreditCheck>("/credit/check", {
        proposal_id: id,
        cpf: cpf.replace(/\D/g, ""),
      });
      setCredit(res.data);
    } catch (err: unknown) {
      const ax = err as { response?: { data?: { detail?: { error?: string } } } };
      setError(
        ax.response?.data?.detail?.error ?? "Erro ao solicitar análise"
      );
    }
  };

  const handleGenerateContract = async () => {
    setIsGenerating(true);
    setError("");
    try {
      const res = await api.post<Contract>("/contracts/generate", {
        proposal_id: id,
      });
      setContract(res.data);
    } catch (err: unknown) {
      const ax = err as {
        response?: { data?: { detail?: { message?: string; error?: string } } };
      };
      const detail = ax.response?.data?.detail;
      setError(
        typeof detail === "object"
          ? detail?.message ?? detail?.error ?? "Erro ao gerar contrato"
          : String(detail ?? "Erro ao gerar contrato")
      );
    } finally {
      setIsGenerating(false);
    }
  };

  const handleSendForSignature = async () => {
    if (!contract) return;
    setIsSending(true);
    setError("");
    try {
      const res = await api.post<Contract>(
        `/contracts/${contract.id}/send-signature`,
        { message: "Por favor, assine o contrato de compra e venda." }
      );
      setContract(res.data);
    } catch (err: unknown) {
      const ax = err as { response?: { data?: { detail?: { error?: string } } } };
      setError(
        ax.response?.data?.detail?.error ?? "Erro ao enviar para assinatura"
      );
    } finally {
      setIsSending(false);
    }
  };

  if (!Number.isInteger(id)) {
    return (
      <div className="p-6">
        <p className="text-gray-600">Proposta inválida.</p>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-3xl mx-auto space-y-6">
      <h1 className="text-2xl font-bold">Fechamento Digital</h1>

      <div className="flex items-center gap-3 mb-2">
        <Link
          to={`/proposals/${proposalId}/documents`}
          className="flex items-center gap-1.5 text-sm text-blue-600 hover:underline"
        >
          📁 Ver checklist de documentos
        </Link>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded p-3 text-sm text-red-700 flex items-center justify-between">
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setError("")}
            className="text-red-400 hover:text-red-600"
          >
            ✕
          </button>
        </div>
      )}

      <CreditScoreCard
        credit={credit}
        onRequestCredit={handleRequestCredit}
      />

      <div className="border rounded-lg p-4 bg-white">
        <h2 className="font-semibold mb-3">Contrato</h2>
        {!contract && canGenerate && (
          <button
            type="button"
            onClick={handleGenerateContract}
            disabled={isGenerating}
            className="text-sm bg-green-600 text-white px-4 py-2 rounded hover:bg-green-700 disabled:opacity-50"
          >
            {isGenerating ? "Gerando PDF..." : "📄 Gerar Contrato PDF"}
          </button>
        )}
        {contract && (
          <div className="space-y-3">
            <ContractStatusCard contract={contract} />
            {contract.erp_webhook_status === "pending" && (
              <p className="text-xs text-orange-500 mt-1">
                ⏳ Integração ERP pendente
              </p>
            )}
            {contract.read_url && (
              <a
                href={contract.read_url}
                target="_blank"
                rel="noreferrer"
                className="text-sm text-blue-600 underline block"
              >
                📄 Visualizar PDF
              </a>
            )}
            <SignatoryList signatories={contract.signatories} />
            {contract.status === "draft" && canSign && (
              <button
                type="button"
                onClick={handleSendForSignature}
                disabled={isSending}
                className="text-sm bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700 disabled:opacity-50 mt-2"
              >
                {isSending ? "Enviando..." : "✉️ Enviar para Assinatura Digital"}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
