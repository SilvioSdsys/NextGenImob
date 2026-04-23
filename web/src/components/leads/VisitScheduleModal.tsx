import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { Button } from "../ui/Button";
import { Dialog } from "../ui/Dialog";

interface VisitScheduleModalProps {
  leadId: number;
  open: boolean;
  onClose: () => void;
  onSaved: () => void;
}

type LocalTipoForm = "empreendimento" | "apartamento_modelo" | "terreno" | "escritorio" | "outro";

const LOCAL_TIPOS: { value: LocalTipoForm; label: string }[] = [
  { value: "empreendimento", label: "Empreendimento" },
  { value: "apartamento_modelo", label: "Apartamento Modelo" },
  { value: "terreno", label: "Terreno" },
  { value: "escritorio", label: "Escritório" },
  { value: "outro", label: "Outro local" },
];

export function VisitScheduleModal({ leadId, open, onClose, onSaved }: VisitScheduleModalProps) {
  const [form, setForm] = useState({
    data_visita: "",
    hora_inicio: "",
    hora_fim: "",
    local_tipo: "empreendimento" as LocalTipoForm,
    local_endereco: "",
    observacoes: "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) {
      setError("");
      setForm({
        data_visita: "",
        hora_inicio: "",
        hora_fim: "",
        local_tipo: "empreendimento",
        local_endereco: "",
        observacoes: "",
      });
    }
  }, [open]);

  async function salvar() {
    setError("");
    if (!form.data_visita || !form.hora_inicio) {
      setError("Data e hora de início são obrigatórios.");
      return;
    }
    const dataVisita = new Date(`${form.data_visita}T${form.hora_inicio}`);
    if (Number.isNaN(dataVisita.getTime()) || dataVisita < new Date()) {
      setError("A data da visita não pode ser no passado.");
      return;
    }
    setSaving(true);
    try {
      await api.post("/visit-schedules/", {
        lead_id: leadId,
        data_visita: form.data_visita,
        hora_inicio: form.hora_inicio,
        hora_fim: form.hora_fim || null,
        local_tipo: form.local_tipo,
        local_endereco: form.local_endereco || null,
        observacoes: form.observacoes || null,
      });
      onSaved();
    } catch (e: unknown) {
      const detail = (e as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Erro ao agendar visita.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={(next) => !next && onClose()} title="Agendar Visita">
      <div className="flex flex-col gap-3">
        <div className="grid grid-cols-3 gap-3">
          <div className="col-span-3">
            <label className="mb-1 block text-xs font-medium text-slate-600">Data da visita *</label>
            <input
              type="date"
              className="w-full rounded border px-3 py-2 text-sm"
              min={new Date().toISOString().split("T")[0]}
              value={form.data_visita}
              onChange={(e) => setForm((f) => ({ ...f, data_visita: e.target.value }))}
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">Hora início *</label>
            <input
              type="time"
              className="w-full rounded border px-3 py-2 text-sm"
              value={form.hora_inicio}
              onChange={(e) => setForm((f) => ({ ...f, hora_inicio: e.target.value }))}
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600">Hora fim</label>
            <input
              type="time"
              className="w-full rounded border px-3 py-2 text-sm"
              value={form.hora_fim}
              onChange={(e) => setForm((f) => ({ ...f, hora_fim: e.target.value }))}
            />
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Tipo de local</label>
          <select
            className="w-full rounded border px-3 py-2 text-sm"
            value={form.local_tipo}
            onChange={(e) => setForm((f) => ({ ...f, local_tipo: e.target.value as LocalTipoForm }))}
          >
            {LOCAL_TIPOS.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Endereço / referência</label>
          <input
            className="w-full rounded border px-3 py-2 text-sm"
            value={form.local_endereco}
            placeholder="Ex: Rua das Flores, 100"
            onChange={(e) => setForm((f) => ({ ...f, local_endereco: e.target.value }))}
          />
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-slate-600">Observações</label>
          <textarea
            className="w-full rounded border px-3 py-2 text-sm"
            rows={3}
            value={form.observacoes}
            onChange={(e) => setForm((f) => ({ ...f, observacoes: e.target.value }))}
          />
        </div>

        {error && <p className="text-sm text-red-600">{error}</p>}
      </div>

      <div className="mt-4 flex justify-end gap-2">
        <Button variant="outline" size="sm" onClick={onClose}>
          Cancelar
        </Button>
        <Button size="sm" onClick={() => void salvar()} disabled={saving}>
          {saving ? "Salvando..." : "Confirmar agendamento"}
        </Button>
      </div>
    </Dialog>
  );
}

