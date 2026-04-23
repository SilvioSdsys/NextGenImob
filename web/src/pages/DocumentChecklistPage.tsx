/**
 * Painel do corretor: checklist de documentos da proposta.
 * Rota: /proposals/:proposalId/documents (ou embutido na tela de proposta).
 */
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import api from "@/lib/api";
import type { ChecklistResponse, DocumentResponse, DocumentType } from "@/types/document";
import { DOCUMENT_TYPE_LABELS } from "@/types/document";
import ChecklistItem from "@/components/documents/ChecklistItem";

export default function DocumentChecklistPage() {
  const { proposalId } = useParams<{ proposalId: string }>();
  const id = proposalId ? parseInt(proposalId, 10) : NaN;
  const [checklist, setChecklist] = useState<ChecklistResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [addingType, setAddingType] = useState<DocumentType | "">("");
  const [leadId, setLeadId] = useState<number | null>(null);

  const fetchChecklist = async () => {
    if (!id || !Number.isInteger(id)) return;
    setLoading(true);
    try {
      const [checklistRes, proposalRes] = await Promise.all([
        api.get<ChecklistResponse>(`/documents/checklist/${id}`),
        api.get<{ lead_id: number }>(`/proposals/${id}`).catch(() => null),
      ]);
      setChecklist(checklistRes.data);
      const lead =
        checklistRes.data.documents[0]?.lead_id ??
        proposalRes?.data?.lead_id;
      if (lead != null) setLeadId(lead);
    } catch {
      setChecklist(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchChecklist();
  }, [id]);

  const handleAddDocument = async () => {
    if (!addingType || !id || !leadId) return;
    try {
      await api.post("/documents/", {
        lead_id: leadId,
        proposal_id: id,
        type: addingType,
      });
      setAddingType("");
      await fetchChecklist();
    } catch (err: unknown) {
      const ax = err as { response?: { data?: { detail?: string } } };
      alert(ax.response?.data?.detail ?? "Erro ao adicionar documento");
    }
  };

  const handleUpdateDocument = (updated: DocumentResponse) => {
    if (!checklist) return;
    const documents = checklist.documents.map((d) =>
      d.id === updated.id ? updated : d
    );
    const validated = documents.filter((d) => d.status === "validated").length;
    const pending = documents.filter((d) =>
      ["pending", "uploaded", "processing"].includes(d.status)
    ).length;
    const rejected = documents.filter((d) => d.status === "rejected").length;
    setChecklist({
      ...checklist,
      documents,
      validated,
      pending,
      rejected,
      is_complete: documents.length > 0 && validated === documents.length,
    });
  };

  if (!Number.isInteger(id)) {
    return (
      <div className="p-4">
        <p className="text-gray-600">Proposta inválida.</p>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="p-4">
        <p className="text-gray-600">Carregando checklist...</p>
      </div>
    );
  }

  if (!checklist) {
    return (
      <div className="p-4">
        <p className="text-gray-600">Não foi possível carregar o checklist.</p>
      </div>
    );
  }

  return (
    <div className="p-4 max-w-2xl mx-auto">
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-lg font-semibold text-gray-900">
          Documentos da proposta #{id}
        </h1>
        <span
          className={`text-sm px-2 py-1 rounded-full ${
            checklist.is_complete
              ? "bg-green-100 text-green-700"
              : "bg-gray-100 text-gray-600"
          }`}
        >
          {checklist.validated}/{checklist.total} validados
        </span>
      </div>

      {checklist.is_complete && (
        <div className="mb-4 p-3 bg-green-50 border border-green-200 rounded-lg text-sm text-green-800">
          ✅ Checklist completo. Você já pode gerar o contrato.
        </div>
      )}

      <div className="space-y-3 mb-6">
        {checklist.documents.map((doc) => (
          <ChecklistItem
            key={doc.id}
            document={doc}
            onUpdate={handleUpdateDocument}
          />
        ))}
      </div>

      <div className="border rounded-lg p-4 bg-gray-50">
        <p className="text-sm font-medium text-gray-700 mb-2">
          Adicionar documento ao checklist
        </p>
        <div className="flex gap-2 flex-wrap items-center">
          <select
            value={addingType}
            onChange={(e) =>
              setAddingType((e.target.value || "") as DocumentType | "")
            }
            className="text-sm border rounded px-2 py-1"
          >
            <option value="">Selecione o tipo</option>
            {(Object.entries(DOCUMENT_TYPE_LABELS) as [DocumentType, string][]).map(
              ([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              )
            )}
          </select>
          <button
            type="button"
            onClick={handleAddDocument}
            disabled={!addingType || !leadId}
            className="text-sm bg-blue-600 text-white px-3 py-1 rounded hover:bg-blue-700 disabled:opacity-50"
          >
            Adicionar
          </button>
          {!leadId && checklist.documents.length === 0 && (
            <span className="text-xs text-amber-600">
              Adicione ao menos um documento com lead vinculado para obter
              lead_id.
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
