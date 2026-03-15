import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Button } from "../ui/Button";

const schema = z.object({
  type: z.enum(["note", "call", "whatsapp", "email", "visit"]),
  body: z.string().min(3, "Mínimo 3 caracteres").optional(),
  answered: z.boolean().optional(),
  duration_seconds: z.number().min(0).optional(),
  scheduled_at: z.string().optional(),
  address: z.string().optional(),
});

type FormData = z.infer<typeof schema>;

interface LeadInteractionFormProps {
  leadId: number;
  onSubmit: (data: { type: string; body?: string; metadata?: Record<string, unknown> }) => Promise<void>;
  loading: boolean;
}

export function LeadInteractionForm({ leadId: _leadId, onSubmit, loading }: LeadInteractionFormProps) {
  const {
    register,
    handleSubmit,
    reset,
    watch,
    formState: { errors },
  } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: { type: "note", body: "" },
  });

  const type = watch("type");

  const onFormSubmit = async (data: FormData) => {
    const payload: { type: string; body?: string; metadata?: Record<string, unknown> } = {
      type: data.type,
      body: data.body ?? undefined,
    };
    if (data.type === "call") {
      payload.metadata = { answered: data.answered, duration_seconds: data.duration_seconds };
    }
    if (data.type === "visit") {
      payload.metadata = { scheduled_at: data.scheduled_at, address: data.address };
    }
    await onSubmit(payload);
    reset({ type: "note", body: "" });
  };

  return (
    <form onSubmit={handleSubmit(onFormSubmit)} className="space-y-3">
      <div>
        <label className="block text-sm font-medium text-slate-700">Tipo</label>
        <select className="mt-1 w-full rounded-md border border-slate-200 px-3 py-2 text-sm" {...register("type")}>
          <option value="note">Nota</option>
          <option value="call">Ligação</option>
          <option value="whatsapp">WhatsApp</option>
          <option value="email">Email</option>
          <option value="visit">Visita</option>
        </select>
      </div>
      <div>
        <label className="block text-sm font-medium text-slate-700">Conteúdo</label>
        <textarea
          className="mt-1 w-full rounded-md border border-slate-200 px-3 py-2 text-sm"
          rows={3}
          {...register("body")}
        />
        {errors.body && <p className="mt-1 text-xs text-red-600">{errors.body.message}</p>}
      </div>
      {type === "call" && (
        <>
          <label className="flex items-center gap-2">
            <input type="checkbox" {...register("answered")} />
            <span className="text-sm">Atendida</span>
          </label>
          <div>
            <label className="block text-sm text-slate-700">Duração (segundos)</label>
            <input type="number" min={0} className="mt-1 w-24 rounded border px-2 py-1 text-sm" {...register("duration_seconds", { valueAsNumber: true })} />
          </div>
        </>
      )}
      {type === "visit" && (
        <>
          <div>
            <label className="block text-sm text-slate-700">Data e hora</label>
            <input type="datetime-local" className="mt-1 rounded border px-2 py-1 text-sm" {...register("scheduled_at")} />
          </div>
          <div>
            <label className="block text-sm text-slate-700">Endereço</label>
            <input type="text" className="mt-1 w-full rounded border px-2 py-1 text-sm" {...register("address")} />
          </div>
        </>
      )}
      <Button type="submit" disabled={loading}>
        {loading ? "Enviando..." : "Registrar"}
      </Button>
    </form>
  );
}
