import type { DocumentResponse } from "@/types/document";

interface Props {
  doc: DocumentResponse;
}

export default function OcrStatusBadge({ doc }: Props) {
  if (!doc.ocr_status || doc.ocr_status === "skipped") return null;

  const configs: Record<string, { color: string; label: string }> = {
    pending: { color: "text-gray-500", label: "OCR na fila" },
    processing: { color: "text-blue-500", label: "OCR em andamento..." },
    done: {
      color: "text-green-600",
      label: `OCR concluído (${Math.round((doc.ocr_confidence ?? 0) * 100)}%)`,
    },
    failed: {
      color: "text-orange-500",
      label: "OCR falhou — validação manual necessária",
    },
  };

  const config = configs[doc.ocr_status];
  if (!config) return null;

  const isMock =
    !!doc.ocr_data && typeof (doc.ocr_data as any).mock !== "undefined";

  return (
    <div className={`text-xs mt-1 ${config.color}`}>
      🔍 {config.label}
      {isMock && (
        <span className="ml-1 text-gray-400">(modo simulado)</span>
      )}
    </div>
  );
}

