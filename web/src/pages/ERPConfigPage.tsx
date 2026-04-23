import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link2, Loader2, Plus } from "lucide-react";
import { api } from "@/lib/api";
import type { ERPTestResult, ERPSyncLogDTO, TenantERPConfigDTO } from "@/types/erp";
import { Button } from "@/components/ui/Button";
import { Sheet } from "@/components/ui/Sheet";

const ERP_LABELS: Record<string, string> = {
  sienge: "Sienge",
  omie: "Omie",
  sap: "SAP",
  generic: "Genérico",
};

export function ERPConfigPage() {
  const qc = useQueryClient();
  const [sheetOpen, setSheetOpen] = useState(false);
  const [logsFor, setLogsFor] = useState<number | null>(null);

  const { data: configs = [], isLoading } = useQuery({
    queryKey: ["erp-configs"],
    queryFn: () => api.get<TenantERPConfigDTO[]>("/erp-configs/").then((r) => r.data),
    staleTime: 60_000,
  });

  const createMut = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post<TenantERPConfigDTO>("/erp-configs/", body),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["erp-configs"] });
      setSheetOpen(false);
    },
  });

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-4 md:p-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Integrações ERP</h1>
          <p className="mt-1 text-sm text-slate-500">
            Webhooks de saída após venda assinada (Sienge, Omie ou URL genérica). Entrada:{" "}
            <code className="rounded bg-slate-100 px-1 text-xs">
              POST /api/v1/erp/webhook/&#123;tenant_id&#125;/&#123;config_id&#125;
            </code>
          </p>
        </div>
        <Button type="button" onClick={() => setSheetOpen(true)} className="shrink-0 gap-2">
          <Plus className="h-4 w-4" />
          Nova integração
        </Button>
      </div>

      {isLoading && (
        <div className="flex items-center gap-2 text-slate-500">
          <Loader2 className="h-5 w-5 animate-spin" /> Carregando…
        </div>
      )}

      {!isLoading && configs.length === 0 && (
        <div className="rounded-xl border-2 border-dashed border-slate-200 py-12 text-center text-slate-400">
          <Link2 className="mx-auto mb-2 h-10 w-10 opacity-50" />
          <p className="text-lg font-medium text-slate-600">Nenhuma integração ERP</p>
          <p className="mt-1 text-sm">Configure um webhook para o ERP receber vendas finalizadas.</p>
        </div>
      )}

      <div className="space-y-3">
        {configs.map((config) => (
          <ERPConfigCard key={config.id} config={config} onOpenLogs={() => setLogsFor(config.id)} />
        ))}
      </div>

      <Sheet open={sheetOpen} onOpenChange={setSheetOpen} side="right">
        <div className="flex h-full flex-col border-b border-slate-100 p-4">
          <h2 className="text-lg font-semibold text-slate-900">Nova integração ERP</h2>
          <p className="text-xs text-slate-500">Webhook de saída ao finalizar venda.</p>
        </div>
        <NewERPConfigForm
          loading={createMut.isPending}
          onSubmit={(values) => createMut.mutate(values)}
          onCancel={() => setSheetOpen(false)}
        />
      </Sheet>

      {logsFor != null && (
        <LogsSheet configId={logsFor} onClose={() => setLogsFor(null)} />
      )}
    </div>
  );
}

function ERPConfigCard({
  config,
  onOpenLogs,
}: {
  config: TenantERPConfigDTO;
  onOpenLogs: () => void;
}) {
  const [testResult, setTestResult] = useState<ERPTestResult | null>(null);
  const testMut = useMutation({
    mutationFn: () => api.post<ERPTestResult>(`/erp-configs/${config.id}/test`).then((r) => r.data),
    onSuccess: (data) => setTestResult(data),
  });

  const label = ERP_LABELS[config.erp_type] ?? config.erp_type;
  const urlPreview = config.webhook_url
    ? config.webhook_url.length > 48
      ? `${config.webhook_url.slice(0, 48)}…`
      : config.webhook_url
    : "URL não configurada (modo mock ao finalizar venda)";

  return (
    <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center sm:justify-between">
      <div className="flex min-w-0 items-start gap-4">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-blue-50 text-sm font-bold text-blue-700">
          {label[0] ?? "?"}
        </div>
        <div className="min-w-0">
          <p className="font-medium text-slate-900">{config.name}</p>
          <p className="truncate text-sm text-slate-500">
            {label} · {urlPreview}
          </p>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2 sm:justify-end">
        <span
          className={`rounded-full px-2 py-1 text-xs font-medium ${
            config.is_active ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-500"
          }`}
        >
          {config.is_active ? "Ativo" : "Inativo"}
        </span>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={testMut.isPending}
            onClick={() => {
              setTestResult(null);
              testMut.mutate();
            }}
          >
            {testMut.isPending ? "Testando…" : "Testar"}
          </Button>
          {testResult && (
            <span className={`text-xs ${testResult.success ? "text-green-600" : "text-red-600"}`}>
              {testResult.success ? `✓ ${testResult.status_code ?? "OK"}` : `✗ ${testResult.error ?? "Falhou"}`}
            </span>
          )}
        </div>
        <Button type="button" variant="ghost" size="sm" onClick={onOpenLogs}>
          Logs
        </Button>
      </div>
    </div>
  );
}

function NewERPConfigForm({
  onSubmit,
  onCancel,
  loading,
}: {
  onSubmit: (v: Record<string, unknown>) => void;
  onCancel: () => void;
  loading: boolean;
}) {
  const [erpType, setErpType] = useState<string>("generic");
  const [name, setName] = useState("");
  const [webhookUrl, setWebhookUrl] = useState("");
  const [webhookSecret, setWebhookSecret] = useState("");
  const [empresaId, setEmpresaId] = useState("");
  const [empreendimentoId, setEmpreendimentoId] = useState("");
  const [codigoCliente, setCodigoCliente] = useState("");
  const [codigoProjeto, setCodigoProjeto] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const erp_config: Record<string, string> = {};
    if (erpType === "sienge") {
      if (empresaId) erp_config.empresa_id = empresaId;
      if (empreendimentoId) erp_config.empreendimento_id = empreendimentoId;
    }
    if (erpType === "omie") {
      if (codigoCliente) erp_config.codigo_cliente = codigoCliente;
      if (codigoProjeto) erp_config.codigo_projeto = codigoProjeto;
    }
    onSubmit({
      erp_type: erpType,
      name: name.trim() || "Integração",
      webhook_url: webhookUrl.trim() || null,
      webhook_secret: webhookSecret.trim() || null,
      erp_config: Object.keys(erp_config).length ? erp_config : null,
    });
  };

  return (
    <form onSubmit={handleSubmit} className="flex h-full flex-col gap-4 p-4">
      <label className="block text-sm">
        <span className="text-slate-600">Tipo</span>
        <select
          className="mt-1 w-full rounded border border-slate-200 px-3 py-2 text-sm"
          value={erpType}
          onChange={(e) => setErpType(e.target.value)}
        >
          <option value="generic">Genérico</option>
          <option value="sienge">Sienge</option>
          <option value="omie">Omie</option>
          <option value="sap">SAP</option>
        </select>
      </label>
      <label className="block text-sm">
        <span className="text-slate-600">Nome</span>
        <input
          className="mt-1 w-full rounded border border-slate-200 px-3 py-2 text-sm"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Ex.: Sienge Produção"
          required
        />
      </label>
      <label className="block text-sm">
        <span className="text-slate-600">Webhook URL (saída)</span>
        <input
          className="mt-1 w-full rounded border border-slate-200 px-3 py-2 text-sm"
          value={webhookUrl}
          onChange={(e) => setWebhookUrl(e.target.value)}
          placeholder="https://..."
        />
      </label>
      <label className="block text-sm">
        <span className="text-slate-600">Webhook secret (HMAC saída)</span>
        <input
          className="mt-1 w-full rounded border border-slate-200 px-3 py-2 text-sm"
          type="password"
          value={webhookSecret}
          onChange={(e) => setWebhookSecret(e.target.value)}
        />
      </label>
      {erpType === "sienge" && (
        <>
          <label className="block text-sm">
            <span className="text-slate-600">empresa_id</span>
            <input
              className="mt-1 w-full rounded border border-slate-200 px-3 py-2 text-sm"
              value={empresaId}
              onChange={(e) => setEmpresaId(e.target.value)}
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-600">empreendimento_id</span>
            <input
              className="mt-1 w-full rounded border border-slate-200 px-3 py-2 text-sm"
              value={empreendimentoId}
              onChange={(e) => setEmpreendimentoId(e.target.value)}
            />
          </label>
        </>
      )}
      {erpType === "omie" && (
        <>
          <label className="block text-sm">
            <span className="text-slate-600">codigo_cliente</span>
            <input
              className="mt-1 w-full rounded border border-slate-200 px-3 py-2 text-sm"
              value={codigoCliente}
              onChange={(e) => setCodigoCliente(e.target.value)}
            />
          </label>
          <label className="block text-sm">
            <span className="text-slate-600">codigo_projeto</span>
            <input
              className="mt-1 w-full rounded border border-slate-200 px-3 py-2 text-sm"
              value={codigoProjeto}
              onChange={(e) => setCodigoProjeto(e.target.value)}
            />
          </label>
        </>
      )}
      <div className="mt-auto flex gap-2 border-t border-slate-100 pt-4">
        <Button type="button" variant="outline" onClick={onCancel}>
          Cancelar
        </Button>
        <Button type="submit" disabled={loading}>
          {loading ? "Salvando…" : "Salvar"}
        </Button>
      </div>
    </form>
  );
}

function LogsSheet({ configId, onClose }: { configId: number; onClose: () => void }) {
  const { data: logs = [], isLoading } = useQuery({
    queryKey: ["erp-configs", configId, "logs"],
    queryFn: () => api.get<ERPSyncLogDTO[]>(`/erp-configs/${configId}/logs?limit=50`).then((r) => r.data),
    enabled: configId > 0,
  });

  return (
    <Sheet open onOpenChange={(o) => !o && onClose()} side="right">
      <div className="border-b border-slate-100 p-4">
        <h2 className="text-lg font-semibold text-slate-900">Logs · config #{configId}</h2>
      </div>
      <div className="flex h-[calc(100%-4rem)] flex-col gap-2 overflow-y-auto p-4">
        {isLoading && <p className="text-sm text-slate-500">Carregando…</p>}
        {!isLoading && logs.length === 0 && <p className="text-sm text-slate-500">Nenhum log ainda.</p>}
        {logs.map((log) => (
          <details
            key={log.id}
            className="rounded-lg border border-slate-100 bg-slate-50/80 p-3 text-xs text-slate-700"
          >
            <summary className="cursor-pointer font-medium text-slate-900">
              {log.created_at.slice(0, 19)} · {log.event_type} ·{" "}
              <span
                className={
                  log.status === "success" ? "text-green-600" : log.status === "failed" ? "text-red-600" : ""
                }
              >
                {log.status}
              </span>{" "}
              · HTTP {log.response_status ?? "—"} · tentativa {log.attempt_number}
            </summary>
            {log.error_message && <p className="mt-2 text-red-600">{log.error_message}</p>}
            {log.response_body && (
              <pre className="mt-2 max-h-32 overflow-auto whitespace-pre-wrap rounded bg-white p-2">
                {log.response_body}
              </pre>
            )}
          </details>
        ))}
      </div>
    </Sheet>
  );
}
