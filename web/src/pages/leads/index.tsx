import { useEffect, useState, useCallback } from "react";
import { Plus } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { api } from "../../lib/api";
import { useAuthStore } from "../../store/auth";
import { useLeadsStore } from "../../store/leads";
import { useLeadFilters } from "../../hooks/useLeadFilters";
import { useLeads } from "../../hooks/useLeads";
import { useWebSocket } from "../../hooks/useWebSocket";
import { setLeadToast, leadToast } from "../../hooks/useLeadMutations";
import { LeadFilters } from "../../components/leads/LeadFilters";
import { LeadKanbanBoard } from "../../components/leads/LeadKanbanBoard";
import { LeadDetailDrawer } from "../../components/leads/LeadDetailDrawer";
import { Button } from "../../components/ui/Button";
import { Dialog } from "../../components/ui/Dialog";
import type { LeadSource } from "../../types/leads";
import { SOURCE_LABELS } from "../../types/leads";

const newLeadSchema = z.object({
  name: z.string().min(1, "Nome obrigatório"),
  phone: z.string().optional(),
  email: z.string().email("Email inválido").optional().or(z.literal("")),
  source: z.enum([
    "facebook", "instagram", "vivareal", "zapimoveis", "olx", "site", "whatsapp", "manual", "indicacao", "outro",
  ] as const),
  development_id: z.number().optional().nullable(),
});

type NewLeadForm = z.infer<typeof newLeadSchema>;

export default function LeadsPage() {
  const user = useAuthStore((s) => s.user);
  const {
    filters,
    setFilter,
    resetFilters,
    hasActiveFilters,
    page,
    pageSize,
  } = useLeadFilters();

  const addLeadToStore = useLeadsStore((s) => s.addLeadToStore);
  const updateLeadInStore = useLeadsStore((s) => s.updateLeadInStore);
  const selectedLeadId = useLeadsStore((s) => s.selectedLeadId);
  const isDrawerOpen = useLeadsStore((s) => s.isDrawerOpen);
  const closeDrawer = useLeadsStore((s) => s.closeDrawer);

  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" } | null>(null);
  const [newLeadOpen, setNewLeadOpen] = useState(false);

  const { data, isLoading, error, refetch } = useLeads(filters, page, pageSize);
  const refetchRef = useCallback(refetch, [refetch]);
  useWebSocket(user?.user_id ?? 0, {
    onNewLead: (lead) => {
      addLeadToStore(lead);
      refetchRef();
    },
    onLeadUpdated: (lead) => {
      updateLeadInStore(lead);
    },
  });

  useEffect(() => {
    setLeadToast((msg, type) => setToast({ msg, type: type ?? "success" }));
  }, []);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(t);
  }, [toast]);

  const total = data?.total ?? 0;

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      {toast && (
        <div
          style={{
            position: "fixed",
            left: "50%",
            top: 16,
            zIndex: 60,
            transform: "translateX(-50%)",
            borderRadius: "var(--radius-md)",
            padding: "8px 16px",
            fontSize: "14px",
            fontWeight: 500,
            boxShadow: "var(--shadow-lg)",
            background: toast.type === "error" ? "var(--color-danger)" : "var(--color-success)",
            color: "var(--color-text-inverse)",
          }}
        >
          {toast.msg}
        </div>
      )}

      <header
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 16,
          borderBottom: "1px solid var(--color-border)",
          background: "var(--color-surface)",
          padding: "12px 16px",
          flexShrink: 0,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <h1
            style={{
              fontFamily: "'Plus Jakarta Sans', sans-serif",
              fontSize: "22px",
              fontWeight: 800,
              color: "var(--color-text-primary)",
              margin: 0,
              lineHeight: 1.2,
            }}
          >
            Leads
          </h1>
          <span
            style={{
              borderRadius: "999px",
              background: "var(--color-surface-3)",
              padding: "2px 10px",
              fontSize: "13px",
              fontWeight: 600,
              color: "var(--color-text-secondary)",
            }}
          >
            {total}
          </span>
          <button
            type="button"
            onClick={() => setNewLeadOpen(true)}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "6px",
              padding: "8px 16px",
              borderRadius: "var(--radius-md)",
              background: "linear-gradient(135deg, #2563eb, #1d4ed8)",
              color: "white",
              fontSize: "13px",
              fontWeight: 700,
              border: "none",
              cursor: "pointer",
              boxShadow: "0 4px 12px rgba(37,99,235,0.3)",
              transition: "all 0.15s ease",
            }}
          >
            <Plus size={16} /> Novo Lead
          </button>
        </div>
      </header>

      <div style={{ flex: 1, overflow: "hidden", padding: 24 }}>
        <LeadFilters
          filters={filters}
          setFilter={setFilter}
          resetFilters={resetFilters}
          hasActiveFilters={hasActiveFilters}
          total={total}
          page={page}
          pageSize={pageSize}
        />

        {isLoading && (
          <p
            style={{
              padding: "16px 0",
              fontSize: "14px",
              color: "var(--color-text-muted)",
            }}
          >
            Carregando...
          </p>
        )}
        {error && (
          <div
            role="alert"
            style={{
              marginTop: 16,
              padding: "12px 16px",
              borderRadius: "var(--radius-md)",
              background: "#fef2f2",
              border: "1px solid #fecaca",
              fontSize: "13px",
              color: "#b91c1c",
            }}
          >
            <div>{error?.message ?? "Erro ao carregar leads."}</div>
            <Button variant="secondary" size="sm" onClick={refetch} style={{ marginTop: 8 }}>
              Tentar de novo
            </Button>
          </div>
        )}
        {!isLoading && !error && total === 0 && (
          <div
            style={{
              marginTop: 16,
              padding: "16px",
              borderRadius: "var(--radius-md)",
              background: "var(--color-surface-elevated)",
              border: "1px solid var(--color-border)",
              fontSize: "14px",
              color: "var(--color-text-secondary)",
            }}
          >
            Nenhum lead encontrado.
            {hasActiveFilters ? (
              <> Limpe os filtros para ver todos ou crie um novo lead.</>
            ) : (
              <> Crie um novo lead usando o botão acima.</>
            )}
            {hasActiveFilters && (
              <div style={{ marginTop: 8 }}>
                <Button variant="secondary" size="sm" onClick={resetFilters}>
                  Limpar filtros
                </Button>
              </div>
            )}
          </div>
        )}
        {!isLoading && !error && total > 0 && <LeadKanbanBoard onLeadMoved={refetch} />}
      </div>

      <LeadDetailDrawer
        leadId={selectedLeadId}
        open={isDrawerOpen}
        onClose={closeDrawer}
        refetchLeads={refetch}
      />

      <NewLeadDialog
        open={newLeadOpen}
        onOpenChange={setNewLeadOpen}
        onSuccess={() => {
          setNewLeadOpen(false);
          refetch();
        }}
      />
    </div>
  );
}

function NewLeadDialog({
  open,
  onOpenChange,
  onSuccess,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSuccess: () => void;
}) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<NewLeadForm>({
    resolver: zodResolver(newLeadSchema),
    defaultValues: { name: "", phone: "", email: "", source: "site", development_id: null },
  });

  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (data: NewLeadForm) => {
    setSubmitting(true);
    try {
      await api.post("/leads/", {
        name: data.name,
        phone: data.phone || undefined,
        email: data.email || undefined,
        source: data.source,
        development_id: data.development_id ?? undefined,
      });
      leadToast("Lead criado");
      reset();
      onSuccess();
    } catch (e) {
      leadToast("Erro ao criar lead", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Novo Lead">
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-3">
        <div>
          <label className="block text-sm font-medium text-slate-700">Nome *</label>
          <input
            className="mt-1 w-full rounded-md border border-slate-200 px-3 py-2 text-sm"
            {...register("name")}
          />
          {errors.name && <p className="mt-0.5 text-sm text-red-600">{errors.name.message}</p>}
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700">Telefone</label>
          <input
            className="mt-1 w-full rounded-md border border-slate-200 px-3 py-2 text-sm"
            {...register("phone")}
          />
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700">Email</label>
          <input
            type="email"
            className="mt-1 w-full rounded-md border border-slate-200 px-3 py-2 text-sm"
            {...register("email")}
          />
          {errors.email && <p className="mt-0.5 text-sm text-red-600">{errors.email.message}</p>}
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700">Origem</label>
          <select
            className="mt-1 w-full rounded-md border border-slate-200 px-3 py-2 text-sm"
            {...register("source")}
          >
            {(Object.entries(SOURCE_LABELS) as [LeadSource, string][]).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-700">ID Empreendimento</label>
          <input
            type="number"
            className="mt-1 w-full rounded-md border border-slate-200 px-3 py-2 text-sm"
            {...register("development_id", { valueAsNumber: true })}
          />
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
            Cancelar
          </Button>
          <Button type="submit" disabled={submitting}>
            {submitting ? "Criando..." : "Criar"}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
