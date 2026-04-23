/**
 * Item do checklist de documentos: status, OCR, ações (enviar link, validar, rejeitar).
 */
import { useState, useEffect } from "react";
import api from "@/lib/api";
import type { DocumentResponse } from "@/types/document";
import OcrStatusBadge from "./OcrStatusBadge";

interface Props {
  document: DocumentResponse;
  onUpdate: (updated: DocumentResponse) => void;
}

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-gray-100 text-gray-600",
  uploaded: "bg-yellow-100 text-yellow-700",
  processing: "bg-blue-100 text-blue-700",
  validated: "bg-green-100 text-green-700",
  rejected: "bg-red-100 text-red-700",
};

const STATUS_LABELS: Record<string, string> = {
  pending: "Aguardando envio",
  uploaded: "Recebido",
  processing: "Processando OCR...",
  validated: "Validado",
  rejected: "Rejeitado",
};

const TYPE_LABELS: Record<string, string> = {
  rg: "RG / CNH",
  cpf: "CPF",
  income_proof: "Comprovante de Renda",
  address_proof: "Comprovante de Residência",
  fgts_statement: "Extrato FGTS",
  bank_statement: "Extrato Bancário",
  marriage_cert: "Certidão de Casamento",
  other: "Outro Documento",
};

export default function ChecklistItem({ document: doc, onUpdate }: Props) {
  const [showRejectModal, setShowRejectModal] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const [isSendingLink, setIsSendingLink] = useState(false);
  const [manualLink, setManualLink] = useState<string | null>(null);

  useEffect(() => {
    if (doc.status !== "processing") return;
    const interval = setInterval(async () => {
      try {
        const res = await api.get<{
          document_id: number;
          ocr_status?: string;
          ocr_data?: Record<string, unknown>;
          ocr_confidence?: number;
          status: string;
          rejection_reason?: string;
        }>(`/documents/${doc.id}/ocr-status`);
        if (res.data.status !== "processing") {
          onUpdate({ ...doc, ...res.data, id: doc.id } as DocumentResponse);
          clearInterval(interval);
        }
      } catch {
        /* ignorar */
      }
    }, 3000);
    const timeout = setTimeout(() => clearInterval(interval), 120_000);
    return () => {
      clearInterval(interval);
      clearTimeout(timeout);
    };
  }, [doc.status, doc.id, onUpdate]);

  const handleValidate = async () => {
    const res = await api.post<DocumentResponse>(
      `/documents/${doc.id}/validate`,
      {}
    );
    onUpdate(res.data);
  };

  const handleReject = async () => {
    if (rejectReason.trim().length < 10) return;
    const res = await api.post<DocumentResponse>(
      `/documents/${doc.id}/reject`,
      { rejection_reason: rejectReason }
    );
    onUpdate(res.data);
    setShowRejectModal(false);
    setRejectReason("");
  };

  const handleSendLink = async () => {
    setIsSendingLink(true);
    setManualLink(null);
    try {
      const res = await api.post<{
        manual_link?: string;
      }>(`/documents/${doc.id}/send-link`);
      setManualLink(res.data.manual_link ?? null);
    } finally {
      setIsSendingLink(false);
    }
  };

  return (
    <div className="border rounded-lg p-4 bg-white">
      <div className="flex items-center justify-between mb-2">
        <div>
          <span className="font-medium text-sm">
            {TYPE_LABELS[doc.type] ?? doc.type}
          </span>
          {doc.file_name && (
            <span className="text-xs text-gray-400 ml-2">
              {doc.file_name}
            </span>
          )}
        </div>
        <span
          className={`text-xs px-2 py-1 rounded-full font-medium ${STATUS_COLORS[doc.status]}`}
        >
          {STATUS_LABELS[doc.status]}
        </span>
      </div>

      {doc.ocr_status && <OcrStatusBadge doc={doc} />}

      {doc.status === "rejected" && doc.rejection_reason && (
        <div className="mt-2 text-xs text-red-600 bg-red-50 rounded p-2">
          {doc.rejection_reason}
        </div>
      )}

      {doc.read_url && doc.mime_type?.startsWith("image/") && (
        <div className="mt-2">
          <a href={doc.read_url} target="_blank" rel="noreferrer">
            <img
              src={doc.read_url}
              alt="preview"
              className="h-20 rounded border object-cover"
              onError={(e) => {
                (e.target as HTMLImageElement).style.display = "none";
              }}
            />
          </a>
        </div>
      )}
      {doc.read_url && doc.mime_type === "application/pdf" && (
        <a
          href={doc.read_url}
          target="_blank"
          rel="noreferrer"
          className="mt-2 text-xs text-blue-600 underline block"
        >
          📄 Visualizar PDF
        </a>
      )}

      {manualLink && (
        <div className="mt-2 bg-blue-50 border border-blue-200 rounded p-2">
          <p className="text-xs text-blue-700 mb-1 font-medium">
            Link para copiar e enviar ao lead:
          </p>
          <div className="flex items-center gap-2">
            <input
              readOnly
              value={manualLink}
              className="text-xs flex-1 bg-white border rounded px-2 py-1"
              onClick={(e) => {
                (e.target as HTMLInputElement).select();
              }}
            />
            <button
              type="button"
              onClick={() => navigator.clipboard.writeText(manualLink)}
              className="text-xs bg-blue-600 text-white px-2 py-1 rounded"
            >
              Copiar
            </button>
          </div>
        </div>
      )}

      <div className="flex gap-2 mt-3 flex-wrap">
        {doc.status === "pending" && (
          <button
            type="button"
            onClick={handleSendLink}
            disabled={isSendingLink}
            className="text-xs border border-blue-500 text-blue-600 px-2 py-1 rounded hover:bg-blue-50 transition-colors disabled:opacity-50"
          >
            {isSendingLink ? "Enviando..." : "📤 Enviar link ao lead"}
          </button>
        )}

        {doc.status === "rejected" && (
          <button
            type="button"
            onClick={handleSendLink}
            disabled={isSendingLink}
            className="text-xs border border-orange-500 text-orange-600 px-2 py-1 rounded hover:bg-orange-50 transition-colors disabled:opacity-50"
          >
            {isSendingLink ? "Enviando..." : "🔄 Reenviar link"}
          </button>
        )}

        {doc.status === "uploaded" && (
          <>
            <button
              type="button"
              onClick={handleValidate}
              className="text-xs bg-green-600 text-white px-2 py-1 rounded hover:bg-green-700 transition-colors"
            >
              ✓ Validar manualmente
            </button>
            <button
              type="button"
              onClick={() => setShowRejectModal(true)}
              className="text-xs border border-red-400 text-red-500 px-2 py-1 rounded hover:bg-red-50 transition-colors"
            >
              ✕ Rejeitar
            </button>
          </>
        )}

        {doc.status === "validated" && (
          <button
            type="button"
            onClick={() => setShowRejectModal(true)}
            className="text-xs text-gray-400 hover:text-red-500 transition-colors"
          >
            Rever validação
          </button>
        )}
      </div>

      {showRejectModal && (
        <div className="mt-3 border border-red-200 rounded p-3 bg-red-50">
          <textarea
            placeholder="Motivo da rejeição (obrigatório)"
            rows={2}
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            className="w-full text-sm border rounded px-2 py-1 resize-none mb-2"
            autoFocus
          />
          <div className="flex gap-2">
            <button
              type="button"
              onClick={handleReject}
              disabled={rejectReason.trim().length < 10}
              className="text-xs bg-red-600 text-white px-3 py-1 rounded disabled:opacity-50 hover:bg-red-700"
            >
              Confirmar
            </button>
            <button
              type="button"
              onClick={() => {
                setShowRejectModal(false);
                setRejectReason("");
              }}
              className="text-xs border rounded px-3 py-1 hover:bg-white"
            >
              Cancelar
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
