/**
 * Página pública de upload de documento (lead, sem login).
 * URL: /doc-upload/:token — mobile-first.
 */
import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router-dom";

const API_BASE =
  import.meta.env.VITE_API_URL ?? "http://localhost:8000/api/v1";

type UploadState =
  | "idle"
  | "requesting_url"
  | "uploading"
  | "confirming"
  | "success"
  | "error"
  | "token_expired";

const DOC_TYPE_INSTRUCTIONS: Record<
  string,
  { title: string; tips: string[] }
> = {
  rg: {
    title: "RG ou CNH",
    tips: [
      "Fotografe o documento aberto (frente e verso se possível)",
      "Certifique-se que todos os dados estão legíveis",
      "Evite reflexos e sombras sobre o documento",
    ],
  },
  cpf: {
    title: "CPF",
    tips: [
      "Pode ser a carteirinha física ou a página da Receita Federal",
      "O número do CPF deve estar completamente visível",
    ],
  },
  income_proof: {
    title: "Comprovante de Renda",
    tips: [
      "Últimos 3 holerites ou declaração de imposto de renda",
      "Nome e CPF devem estar visíveis",
    ],
  },
  address_proof: {
    title: "Comprovante de Residência",
    tips: [
      "Conta de luz, água, gás ou telefone — últimos 3 meses",
      "Endereço completo deve estar visível",
    ],
  },
  fgts_statement: {
    title: "Extrato do FGTS",
    tips: [
      "Extrato atualizado do seu FGTS pelo app FGTS ou Caixa",
      "Deve mostrar o saldo disponível",
    ],
  },
  bank_statement: {
    title: "Extrato Bancário",
    tips: [
      "Extrato dos últimos 3 meses com seu nome visível",
      "Pode ser o extrato digital do aplicativo do banco",
    ],
  },
  marriage_cert: {
    title: "Certidão de Casamento",
    tips: [
      "Certidão original ou cópia autenticada",
      "Todos os dados devem estar legíveis",
    ],
  },
  other: {
    title: "Documento",
    tips: [
      "Certifique-se de que o documento está legível",
      "Arquivos aceitos: JPG, PNG, PDF (máx. 10MB)",
    ],
  },
};

export default function DocumentUploadPage() {
  const { token } = useParams<{ token: string }>();
  const [state, setState] = useState<UploadState>("requesting_url");
  const [errorMessage, setErrorMessage] = useState("");
  const [progress, setProgress] = useState(0);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [docType, setDocType] = useState<string>("other");
  const [documentId, setDocumentId] = useState<number | null>(null);
  const [presignedUrl, setPresignedUrl] = useState<string | null>(null);

  const instructions = DOC_TYPE_INSTRUCTIONS[docType] ?? DOC_TYPE_INSTRUCTIONS.other;

  useEffect(() => {
    if (!token) {
      setState("error");
      setErrorMessage("Link inválido.");
      return;
    }

    const validateToken = async () => {
      try {
        setState("requesting_url");
        setProgress(0);
        setErrorMessage("");

        const urlRes = await fetch(`${API_BASE}/documents/upload-url`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ upload_token: token }),
        });

        if (urlRes.status === 410) {
          setState("token_expired");
          return;
        }
        if (urlRes.status === 404) {
          setState("error");
          setErrorMessage("Link inválido. Solicite um novo envio ao corretor.");
          return;
        }

        if (!urlRes.ok) {
          const err = await urlRes.json().catch(() => ({}));
          throw new Error(err?.detail?.error ?? "Erro ao preparar upload");
        }

        const data = await urlRes.json();
        setPresignedUrl(data.presigned_url ?? null);
        setDocumentId(data.document_id ?? null);
        setDocType(data.document_type ?? "other");
        setState("idle");
      } catch (err: unknown) {
        setErrorMessage(
          err instanceof Error ? err.message : "Não foi possível validar o link."
        );
        setState("error");
      }
    };

    void validateToken();
  }, [token]);

  const handleFileSelect = async (file: File) => {
    if (!token || !presignedUrl || !documentId) return;

    const allowedTypes = [
      "image/jpeg",
      "image/jpg",
      "image/png",
      "image/webp",
      "application/pdf",
    ];
    if (!allowedTypes.includes(file.type)) {
      setErrorMessage("Formato não suportado. Use JPG, PNG, WEBP ou PDF.");
      setState("error");
      return;
    }
    const maxBytes = 10 * 1024 * 1024;
    if (file.size > maxBytes) {
      setErrorMessage("Arquivo muito grande. Máximo permitido: 10MB.");
      setState("error");
      return;
    }

    setState("uploading");
    setProgress(10);

    try {
      const uploadRes = await fetch(presignedUrl as string, {
        method: "PUT",
        body: file,
        headers: { "Content-Type": file.type },
      });

      if (!uploadRes.ok && uploadRes.status === 403) {
        setErrorMessage(
          "O link expirou durante o envio. Por favor, tente novamente."
        );
        setState("error");
        return;
      }
      if (!uploadRes.ok) {
        throw new Error("Falha ao enviar arquivo para o servidor");
      }
      setProgress(70);

      setState("confirming");
      const confirmRes = await fetch(
        `${API_BASE}/documents/${documentId as number}/confirm`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            upload_token: token,
            file_name: file.name,
            file_size_kb: Math.ceil(file.size / 1024),
            mime_type: file.type,
          }),
        }
      );

      if (!confirmRes.ok) {
        const err = await confirmRes.json();
        throw new Error(err?.detail?.error ?? "Erro ao confirmar envio");
      }

      setProgress(100);
      setState("success");
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Ocorreu um erro. Tente novamente."
      );
      setState("error");
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col items-center justify-center p-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-sm p-6">
        <div className="text-center mb-6">
          <div className="text-3xl mb-2">📄</div>
          <h1 className="text-xl font-bold text-gray-900">
            Envio de {instructions.title}
          </h1>
          <p className="text-sm text-gray-500 mt-1">
            Faça o envio do documento solicitado pelo seu corretor
          </p>
        </div>

        {state === "idle" && (
          <div className="bg-blue-50 rounded-xl p-4 mb-6">
            <p className="text-sm font-medium text-blue-800 mb-2">
              Como fotografar:
            </p>
            <ul className="space-y-1">
              {instructions.tips.map((tip, i) => (
                <li
                  key={i}
                  className="text-sm text-blue-700 flex gap-2"
                >
                  <span>•</span>
                  <span>{tip}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {state === "idle" && (
          <>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/jpg,image/png,image/webp,application/pdf"
              capture="environment"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) handleFileSelect(file);
              }}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="w-full bg-blue-600 text-white rounded-xl py-4 text-base font-semibold hover:bg-blue-700 active:bg-blue-800 transition-colors flex items-center justify-center gap-2"
            >
              📷 Fotografar ou Selecionar Arquivo
            </button>
            <p className="text-center text-xs text-gray-400 mt-3">
              JPG, PNG, WEBP ou PDF · Máximo 10MB
            </p>
          </>
        )}

        {(state === "requesting_url" ||
          state === "uploading" ||
          state === "confirming") && (
          <div className="text-center py-4">
            <div className="w-full bg-gray-100 rounded-full h-2 mb-4">
              <div
                className="bg-blue-600 h-2 rounded-full transition-all duration-500"
                style={{ width: `${progress}%` }}
              />
            </div>
            <p className="text-sm text-gray-600">
              {state === "requesting_url" && "Preparando envio..."}
              {state === "uploading" && `Enviando arquivo... ${progress}%`}
              {state === "confirming" && "Finalizando..."}
            </p>
          </div>
        )}

        {state === "success" && (
          <div className="text-center py-4">
            <div className="text-5xl mb-3">✅</div>
            <h2 className="text-lg font-bold text-green-700">
              Documento enviado!
            </h2>
            <p className="text-sm text-gray-600 mt-2">
              Seu documento foi recebido com sucesso. O corretor será
              notificado após a validação automática.
            </p>
          </div>
        )}

        {state === "error" && (
          <div className="text-center py-4">
            <div className="text-4xl mb-3">⚠️</div>
            <h2 className="text-base font-semibold text-red-700">
              {errorMessage}
            </h2>
            <button
              type="button"
              onClick={() => {
                setState("idle");
                setErrorMessage("");
              }}
              className="mt-4 text-sm text-blue-600 underline"
            >
              Tentar novamente
            </button>
          </div>
        )}

        {state === "token_expired" && (
          <div className="text-center py-4">
            <div className="text-4xl mb-3">⏰</div>
            <h2 className="text-base font-semibold text-orange-700">
              Link expirado
            </h2>
            <p className="text-sm text-gray-600 mt-2">
              Este link de upload expirou. Entre em contato com seu corretor
              para receber um novo link.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

