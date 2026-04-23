import { useEffect, useState } from "react";
import { useLocation, useParams, useSearchParams } from "react-router-dom";
import { api } from "@/lib/api";
import SalesMap from "@/components/inventory/SalesMap";
import type { Development, Unit } from "@/types/inventory";

export default function InventoryPage() {
  const { developmentId } = useParams<{ developmentId: string }>();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const leadIdParam = searchParams.get("lead_id");
  const parsedFromUrl = leadIdParam ? Number.parseInt(leadIdParam, 10) : NaN;
  const state = location.state as
    | { leadId?: number; leadName?: string }
    | null
    | undefined;
  const leadId =
    state?.leadId ??
    (Number.isFinite(parsedFromUrl) ? parsedFromUrl : undefined);
  const leadName = state?.leadName;
  const [development, setDevelopment] = useState<Development | null>(null);
  const [units, setUnits] = useState<Unit[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!developmentId) return;
    Promise.all([
      api.get<Development>(`/developments/${developmentId}`),
      api.get<Unit[]>(`/developments/${developmentId}/units`),
    ])
      .then(([devRes, unitsRes]) => {
        setDevelopment(devRes.data);
        setUnits(unitsRes.data ?? []);
      })
      .catch(() => {
        setDevelopment(null);
        setUnits([]);
      })
      .finally(() => setLoading(false));
  }, [developmentId]);

  if (loading)
    return (
      <div className="p-8 text-center">Carregando espelho de vendas...</div>
    );
  if (!development)
    return (
      <div className="p-8 text-center text-red-500">
        Empreendimento não encontrado.
      </div>
    );

  const statusCounts = {
    available: units.filter((u) => u.status === "available").length,
    reserved: units.filter((u) => u.status === "reserved").length,
    sold: units.filter((u) => u.status === "sold").length,
    blocked: units.filter((u) => u.status === "blocked").length,
  };

  return (
    <div className="p-6">
      <div className="mb-4">
        <h1 className="text-2xl font-bold">{development.name}</h1>
        <p className="text-muted-foreground">
          {development.address}, {development.city}/{development.state}
        </p>
      </div>

      <div className="flex gap-4 mb-4 text-sm">
        {(
          [
            ["available", "Disponíveis"],
            ["reserved", "Reservadas"],
            ["sold", "Vendidas"],
            ["blocked", "Bloqueadas"],
          ] as const
        ).map(([status, label]) => (
          <div
            key={status}
            className="bg-white border rounded p-2 min-w-[80px] text-center"
          >
            <div className="text-lg font-bold">
              {statusCounts[status]}
            </div>
            <div className="text-muted-foreground">{label}</div>
          </div>
        ))}
      </div>

      <SalesMap
        development={development}
        units={units}
        leadId={leadId}
        leadName={leadName}
      />
    </div>
  );
}
