/**
 * Página de importação de tabela de preços via Excel.
 * Rota: /inventory/import (apenas usuários com inventory:manage_price).
 */
import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import api from "@/lib/api";
import { useAuthStore } from "@/store/auth";

interface ImportResult {
  task_id: string;
  status: string;
  message: string;
}

interface ImportProgress {
  processed: number;
  total: number;
  percent: number;
}

interface ImportComplete {
  imported: number;
  skipped: number;
  errors: Array<{ row: number; reason: string }>;
}

export default function InventoryImportPage() {
  const [developmentId, setDevelopmentId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [progress, setProgress] = useState<ImportProgress | null>(null);
  const [result, setResult] = useState<ImportComplete | null>(null);
  const [error, setError] = useState("");
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const navigate = useNavigate();
  const accessToken = useAuthStore((s) => s.accessToken);

  const connectProgressWS = (devId: string, taskId: string, token: string) => {
    const wsBase = import.meta.env.VITE_WS_URL ?? "ws://localhost:8000";
    const ws = new WebSocket(
      `${wsBase.replace(/\/$/, "")}/ws/inventory/${devId}?token=${encodeURIComponent(
        token,
      )}`,
    );

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data) as any;
      if (data.task_id !== taskId) return;

      if (data.type === "import_progress") {
        setProgress({
          processed: data.processed,
          total: data.total,
          percent: data.percent,
        });
      } else if (data.type === "import_complete") {
        setResult({
          imported: data.imported,
          skipped: data.skipped,
          errors: data.errors ?? [],
        });
        setIsUploading(false);
        ws.close();
      }
    };

    ws.onerror = () => {
      ws.close();
    };

    return ws;
  };

  const handleSubmit = async () => {
    if (!developmentId || !file) {
      setError("Selecione um empreendimento e um arquivo .xlsx");
      return;
    }

    setIsUploading(true);
    setError("");
    setProgress(null);
    setResult(null);

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await api.post<ImportResult>(
        `/developments/${developmentId}/units/import`,
        formData,
        {
          headers: { "Content-Type": "multipart/form-data" },
        },
      );

      if (accessToken) {
        connectProgressWS(developmentId, res.data.task_id, accessToken);
      } else {
        setIsUploading(false);
      }
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      setError(
        typeof detail === "object"
          ? detail.message ?? detail.error ?? "Erro ao iniciar importação"
          : String(detail ?? "Erro ao iniciar importação"),
      );
      setIsUploading(false);
    }
  };

  return (
    <div className="p-6 max-w-2xl mx-auto">
      <div className="flex items-center gap-3 mb-6">
        <button
          type="button"
          onClick={() => navigate("/inventory")}
          className="text-sm text-gray-500 hover:text-gray-700"
        >
          ← Inventário
        </button>
        <h1 className="text-2xl font-bold">Importar Tabela de Preços</h1>
      </div>

      <div className="bg-blue-50 rounded-lg p-4 mb-6 text-sm">
        <p className="font-medium text-blue-800 mb-2">
          Formato da planilha (.xlsx)
        </p>
        <p className="text-blue-700">
          A primeira linha deve ser o cabeçalho com as colunas:
        </p>
        <code className="block mt-2 bg-blue-100 rounded p-2 text-xs font-mono">
          unit_number | floor | type | area_m2 | base_price | current_price
        </code>
        <p className="text-blue-700 mt-2">
          Tipos válidos:{" "}
          <code>studio</code>, <code>1br</code>, <code>2br</code>,{" "}
          <code>3br</code>, <code>4br</code>, <code>penthouse</code>,{" "}
          <code>commercial</code>
        </p>
        <p className="text-blue-700 mt-1">
          Colunas opcionais: <code>floor_plan_x</code>,{" "}
          <code>floor_plan_y</code>, <code>floor_plan_width</code>,{" "}
          <code>floor_plan_height</code>
        </p>
      </div>

      <div className="space-y-4">
        <div>
          <label className="block text-sm font-medium mb-1">
            ID do Empreendimento
          </label>
          <input
            type="number"
            placeholder="Ex: 1"
            value={developmentId}
            onChange={(e) => setDevelopmentId(e.target.value)}
            className="w-full border rounded px-3 py-2 text-sm"
          />
          <p className="text-xs text-gray-400 mt-1">
            Acesse{" "}
            <button
              type="button"
              onClick={() => navigate("/inventory")}
              className="text-blue-500 hover:underline"
            >
              /inventory
            </button>{" "}
            para ver os IDs dos empreendimentos.
          </p>
        </div>

        <div>
          <label className="block text-sm font-medium mb-1">Arquivo .xlsx</label>
          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx,.xls"
            className="hidden"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="w-full border-2 border-dashed border-gray-300 rounded-lg p-6 text-center text-gray-500 hover:border-blue-400 hover:text-blue-500 transition-colors"
          >
            {file ? (
              <span className="text-green-600 font-medium">
                ✓ {file.name}
              </span>
            ) : (
              <span>Clique para selecionar o arquivo .xlsx</span>
            )}
          </button>
        </div>

        {error && (
          <div className="text-sm text-red-600 bg-red-50 rounded p-3">
            {error}
          </div>
        )}

        {isUploading && progress && (
          <div>
            <div className="flex justify-between text-sm mb-1">
              <span>Processando...</span>
              <span>{progress.percent}%</span>
            </div>
            <div className="w-full bg-gray-100 rounded-full h-2">
              <div
                className="bg-blue-500 h-2 rounded-full transition-all duration-300"
                style={{ width: `${progress.percent}%` }}
              />
            </div>
            <p className="text-xs text-gray-400 mt-1">
              {progress.processed} de {progress.total} linhas processadas
            </p>
          </div>
        )}

        {result && (
          <div
            className={`rounded-lg p-4 text-sm ${
              result.errors.length === 0 ? "bg-green-50" : "bg-yellow-50"
            }`}
          >
            <p className="font-medium mb-2">Importação concluída!</p>
            <div className="space-y-1">
              <p>
                ✅ Importadas: <strong>{result.imported}</strong>
              </p>
              <p>
                ⏭ Ignoradas (duplicatas): <strong>{result.skipped}</strong>
              </p>
              {result.errors.length > 0 && (
                <div className="mt-2">
                  <p className="text-red-600">
                    ⚠️ Erros ({result.errors.length}):
                  </p>
                  <ul className="mt-1 space-y-0.5">
                    {result.errors.map((e, i) => (
                      <li key={i} className="text-red-500 text-xs">
                        Linha {e.row}: {e.reason}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
            <button
              type="button"
              onClick={() => navigate(`/inventory/${developmentId}`)}
              className="mt-3 text-sm text-blue-600 hover:underline"
            >
              → Ver espelho de vendas atualizado
            </button>
          </div>
        )}

        {!result && (
          <button
            type="button"
            onClick={handleSubmit}
            disabled={isUploading || !file || !developmentId}
            className="w-full bg-blue-600 text-white rounded-lg py-3 font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            {isUploading ? "Importando..." : "📤 Iniciar Importação"}
          </button>
        )}
      </div>
    </div>
  );
}

