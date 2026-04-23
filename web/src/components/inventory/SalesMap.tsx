/**
 * Espelho de vendas — vertical (1 ou N torres), horizontal (quadras) ou mixed.
 */
import { useState, useCallback, useMemo, useEffect } from "react";
import { Sheet } from "@/components/ui/Sheet";
import { useInventoryWS } from "@/hooks/useInventoryWS";
import { useAuthStore } from "@/store/auth";
import { api } from "@/lib/api";
import UnitFilters, { emptyFilters, type Filters } from "./UnitFilters";
import FinancialCalculator from "./FinancialCalculator";
import type {
  Unit,
  Development,
  WSInventoryEvent,
  UnitStatus,
  UnitType,
  DevelopmentLayoutType,
} from "@/types/inventory";
import {
  UNIT_STATUS_COLORS,
  UNIT_TYPE_LABELS,
  UNIT_CATEGORY_LABELS,
  unitDisplayLabel,
} from "@/types/inventory";

interface SalesMapProps {
  development: Development;
  units: Unit[];
  leadId?: number;
  leadName?: string;
}

function statusLabel(s: UnitStatus): string {
  switch (s) {
    case "available":
      return "Disponível";
    case "reserved":
      return "Reservado";
    case "sold":
      return "Vendido";
    case "blocked":
      return "Bloqueado";
    default:
      return s;
  }
}

function getTimerLabel(reservedUntil: string): string {
  const diff = new Date(reservedUntil).getTime() - Date.now();
  if (diff <= 0) return "Expirado";
  const mins = Math.floor(diff / 60_000);
  const secs = Math.floor((diff % 60_000) / 1000);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

function parseOptionalNumber(input: string): number | null {
  const raw = input?.trim();
  if (!raw) return null;
  // Suporte PT-BR:
  // - vírgula como separador decimal: "240000,50"
  // - ponto como separador de milhar: "240.000"
  // Se houver vírgula, removemos pontos e convertemos vírgula para ponto.
  let normalized = raw;
  if (normalized.includes(",")) {
    normalized = normalized.replace(/\./g, "").replace(",", ".");
  }
  // Remove qualquer caractere não numérico (mantém - e .)
  normalized = normalized.replace(/[^\d.-]/g, "");
  const n = Number(normalized);
  return Number.isFinite(n) ? n : null;
}

function UnitTile({
  unit,
  onClick,
  className = "",
}: {
  unit: Unit;
  onClick: (u: Unit) => void;
  className?: string;
}) {
  const color = UNIT_STATUS_COLORS[unit.status];
  const label = unitDisplayLabel(unit);
  const price = new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
    maximumFractionDigits: 0,
  }).format(unit.current_price);

  return (
    <button
      type="button"
      onClick={() => onClick(unit)}
      className={`rounded-lg p-2 text-left text-white shadow-sm transition hover:ring-2 hover:ring-blue-400 hover:scale-[1.02] ${className}`}
      style={{ backgroundColor: color }}
    >
      <div className="font-bold text-sm leading-tight">{label}</div>
      <div className="text-[10px] opacity-90 mt-0.5">
        {UNIT_TYPE_LABELS[unit.type as UnitType] ?? unit.type}
      </div>
      <div className="text-[10px] opacity-90">{unit.area_m2} m²</div>
      <div className="text-[10px] font-medium mt-0.5">{price}</div>
      {unit.status === "reserved" && unit.reserved_until && (
        <div className="text-[9px] mt-1 bg-black/20 rounded px-1">
          ⏱ {getTimerLabel(unit.reserved_until)}
        </div>
      )}
    </button>
  );
}

/** Grade vertical: andares do maior ao menor. */
function VerticalFloorGrid({
  units,
  onUnitClick,
}: {
  units: Unit[];
  onUnitClick: (u: Unit) => void;
}) {
  const byFloor = useMemo(() => {
    const m = new Map<number, Unit[]>();
    for (const u of units) {
      const f = u.floor;
      if (!m.has(f)) m.set(f, []);
      m.get(f)!.push(u);
    }
    for (const arr of m.values()) {
      arr.sort((a, b) => a.unit_number.localeCompare(b.unit_number, undefined, { numeric: true }));
    }
    return m;
  }, [units]);

  const floors = [...byFloor.keys()].sort((a, b) => b - a);
  if (floors.length === 0) {
    return (
      <p className="text-muted-foreground text-sm py-8 text-center">
        Nenhuma unidade com os filtros atuais.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      {floors.map((floor) => (
        <div key={floor} className="flex gap-2 items-stretch">
          <div className="w-14 shrink-0 flex items-center justify-center bg-zinc-200 rounded font-semibold text-sm text-zinc-700">
            {floor}º
          </div>
          <div className="flex flex-wrap gap-2 flex-1">
            {byFloor.get(floor)!.map((u) => (
              <UnitTile
                key={u.id}
                unit={u}
                onClick={onUnitClick}
                className="min-w-[88px] max-w-[120px] flex-1"
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function MultiBlockVerticalMap({
  allUnits,
  filteredUnits,
  onUnitClick,
}: {
  allUnits: Unit[];
  filteredUnits: Unit[];
  onUnitClick: (u: Unit) => void;
}) {
  const blocks = useMemo(
    () =>
      [...new Set(allUnits.map((u) => u.block).filter(Boolean))] as string[],
    [allUnits]
  );
  blocks.sort();

  const [selectedBlock, setSelectedBlock] = useState(blocks[0] ?? "");

  useEffect(() => {
    if (blocks.length && !blocks.includes(selectedBlock)) {
      setSelectedBlock(blocks[0]);
    }
  }, [blocks, selectedBlock]);

  if (blocks.length <= 1) {
    return (
      <VerticalFloorGrid units={filteredUnits} onUnitClick={onUnitClick} />
    );
  }

  const blockUnits = filteredUnits.filter((u) => u.block === selectedBlock);

  return (
    <div>
      <div className="flex gap-2 mb-4 flex-wrap">
        {blocks.map((block) => (
          <button
            key={block}
            type="button"
            onClick={() => setSelectedBlock(block)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
              selectedBlock === block
                ? "bg-blue-600 text-white shadow"
                : "bg-zinc-100 text-zinc-800 hover:bg-zinc-200"
            }`}
          >
            {block}
          </button>
        ))}
      </div>
      <VerticalFloorGrid units={blockUnits} onUnitClick={onUnitClick} />
    </div>
  );
}

function HorizontalMap({
  allUnits,
  filteredUnits,
  onUnitClick,
  initialSection,
}: {
  allUnits: Unit[];
  filteredUnits: Unit[];
  onUnitClick: (u: Unit) => void;
  initialSection?: string;
}) {
  const sections = useMemo(
    () =>
      [...new Set(allUnits.map((u) => u.section).filter(Boolean))] as string[],
    [allUnits]
  );
  sections.sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));

  const [selectedSection, setSelectedSection] = useState(
    initialSection && sections.includes(initialSection)
      ? initialSection
      : sections[0] ?? ""
  );

  useEffect(() => {
    if (
      initialSection &&
      sections.includes(initialSection) &&
      initialSection !== selectedSection
    ) {
      setSelectedSection(initialSection);
    }
  }, [initialSection, sections, selectedSection]);

  useEffect(() => {
    if (sections.length && !sections.includes(selectedSection)) {
      setSelectedSection(sections[0]);
    }
  }, [sections, selectedSection]);

  const sectionUnits = filteredUnits.filter((u) => u.section === selectedSection);
  const sorted = [...sectionUnits].sort((a, b) =>
    a.unit_number.localeCompare(b.unit_number, undefined, { numeric: true })
  );

  return (
    <div>
      <div className="flex gap-2 mb-4 flex-wrap">
        {sections.map((sec) => (
          <button
            key={sec}
            type="button"
            onClick={() => setSelectedSection(sec)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition ${
              selectedSection === sec
                ? "bg-blue-600 text-white shadow"
                : "bg-zinc-100 text-zinc-800 hover:bg-zinc-200"
            }`}
          >
            {sec}
          </button>
        ))}
      </div>
      {sorted.length === 0 ? (
        <p className="text-muted-foreground text-sm py-8 text-center">
          Nenhuma unidade nesta quadra com os filtros atuais.
        </p>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-2">
          {sorted.map((u) => (
            <UnitTile key={u.id} unit={u} onClick={onUnitClick} />
          ))}
        </div>
      )}
    </div>
  );
}

function SimpleGridMap({
  units,
  onUnitClick,
}: {
  units: Unit[];
  onUnitClick: (u: Unit) => void;
}) {
  const sorted = [...units].sort((a, b) =>
    a.unit_number.localeCompare(b.unit_number, undefined, { numeric: true })
  );
  return (
    <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-5 gap-2">
      {sorted.map((u) => (
        <UnitTile key={u.id} unit={u} onClick={onUnitClick} />
      ))}
    </div>
  );
}

export default function SalesMap({
  development,
  units: initialUnits,
  leadId,
  leadName,
}: SalesMapProps) {
  const [units, setUnits] = useState<Unit[]>(initialUnits);
  const [selectedUnit, setSelectedUnit] = useState<Unit | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [filters, setFilters] = useState<Filters>(emptyFilters);
  const canReserve = useAuthStore((s) => s.hasPermission("inventory:reserve"));

  const layout: DevelopmentLayoutType =
    development.layout_type ?? "vertical";

  useEffect(() => {
    setUnits(initialUnits);
  }, [initialUnits]);

  const handleWSEvent = useCallback(
    (event: WSInventoryEvent) => {
      const uid = event.unit_id != null ? Number(event.unit_id) : NaN;
      const isUnitChange =
        Number.isFinite(uid) &&
        (event.type === "unit_updated" ||
          event.type === "unit_reserved" ||
          event.type === "unit_released");
      if (!isUnitChange) return;

      const nextStatus =
        event.new_status ??
        (event.type === "unit_reserved"
          ? "reserved"
          : event.type === "unit_released"
            ? "available"
            : undefined);
      if (!nextStatus) return;

      setUnits((prev) =>
        prev.map((u) => {
          if (Number(u.id) !== uid) return u;
          const reservedUntil =
            nextStatus === "available"
              ? undefined
              : event.reserved_until != null
                ? event.reserved_until
                : u.reserved_until;
          return {
            ...u,
            status: nextStatus as UnitStatus,
            reserved_until: reservedUntil,
            current_price: Number(
              event.current_price ?? u.current_price
            ),
          };
        })
      );
      // Importante: o sheet usa `selectedUnit` separado de `units`.
      // Como o WS pode liberar reserva (available) sem interação do usuário,
      // precisamos sincronizar o `selectedUnit` para a UI (status/amarelo/button).
      setSelectedUnit((prev) => {
        if (!prev) return prev;
        if (Number(prev.id) !== uid) return prev;
        const reservedUntil =
          nextStatus === "available"
            ? undefined
            : event.reserved_until != null
              ? event.reserved_until
              : prev.reserved_until;
        return {
          ...prev,
          status: nextStatus as UnitStatus,
          reserved_until: reservedUntil,
          reserved_by: nextStatus === "reserved" ? prev.reserved_by : undefined,
          current_price: Number(event.current_price ?? prev.current_price),
        };
      });
      if (selectedUnit && Number(selectedUnit.id) === uid && nextStatus === "sold") {
        setSheetOpen(false);
      }
    },
    [selectedUnit]
  );

  useInventoryWS(development.id, handleWSEvent);

  const filteredUnits = useMemo(() => {
    const minPrice = parseOptionalNumber(filters.minPrice);
    const maxPrice = parseOptionalNumber(filters.maxPrice);
    const minArea = parseOptionalNumber(filters.minArea);
    const maxArea = parseOptionalNumber(filters.maxArea);

    return units.filter((u) => {
      if (filters.type && u.type !== filters.type) return false;
      if (filters.floor && String(u.floor) !== filters.floor) return false;
      if (filters.block && u.block !== filters.block) return false;
      if (filters.section && u.section !== filters.section) return false;
      if (filters.category && (u.category || "apartment") !== filters.category)
        return false;
      if (filters.status && u.status !== filters.status) return false;
      if (minPrice !== null && u.current_price < minPrice)
        return false;
      if (maxPrice !== null && u.current_price > maxPrice)
        return false;
      if (minArea !== null && u.area_m2 < minArea) return false;
      if (maxArea !== null && u.area_m2 > maxArea) return false;
      return true;
    });
  }, [units, filters]);

  const handleUnitClick = (unit: Unit) => {
    setSelectedUnit(unit);
    setSheetOpen(true);
  };

  const [reserving, setReserving] = useState(false);
  const handleReserve = useCallback(async () => {
    if (!selectedUnit || selectedUnit.status !== "available") return;
    setReserving(true);
    try {
      const { data } = await api.patch<Unit>(
        `/units/${selectedUnit.id}/reserve`
      );
      setUnits((prev) =>
        prev.map((u) => (u.id === data.id ? { ...u, ...data } : u))
      );
      setSelectedUnit((prev) =>
        prev?.id === data.id ? { ...prev, ...data } : prev
      );
    } catch {
      /* 409 etc. */
    } finally {
      setReserving(false);
    }
  }, [selectedUnit]);

  const mapBody = useMemo(() => {
    if (layout === "horizontal") {
      return (
        <HorizontalMap
          allUnits={units}
          filteredUnits={filteredUnits}
          onUnitClick={handleUnitClick}
          initialSection={filters.section || undefined}
        />
      );
    }
    if (layout === "mixed") {
      return (
        <SimpleGridMap units={filteredUnits} onUnitClick={handleUnitClick} />
      );
    }
    return (
      <MultiBlockVerticalMap
        allUnits={units}
        filteredUnits={filteredUnits}
        onUnitClick={handleUnitClick}
      />
    );
  }, [layout, units, filteredUnits, filters.section]);

  const cat = selectedUnit?.category || "apartment";

  return (
    <div className="flex flex-col gap-3 w-full">
      <UnitFilters
        development={development}
        units={units}
        filters={filters}
        onChange={setFilters}
      />

      <div className="flex gap-3 flex-wrap">
        {(Object.entries(UNIT_STATUS_COLORS) as [UnitStatus, string][]).map(
          ([status, color]) => (
            <div key={status} className="flex items-center gap-1.5 text-sm">
              <div
                className="w-3 h-3 rounded-sm"
                style={{ backgroundColor: color }}
              />
              <span className="capitalize text-muted-foreground">
                {statusLabel(status)}
              </span>
            </div>
          )
        )}
      </div>

      <div className="border rounded-lg p-4 bg-zinc-50/80 min-h-[200px]">
        {mapBody}
      </div>

      <Sheet open={sheetOpen} onOpenChange={setSheetOpen}>
        <div className="w-[420px] sm:w-[480px] flex flex-col h-full p-0">
          {selectedUnit && (
            <>
              {/* Header fixo (não rola) */}
              <div className="px-6 py-4 border-b shrink-0">
                <h2 className="text-lg font-semibold flex items-center gap-2 flex-wrap">
                  {unitDisplayLabel(selectedUnit)}
                  <span className="text-xs font-normal text-muted-foreground">
                    ({selectedUnit.unit_number})
                  </span>
                  <span
                    className="text-xs px-2 py-0.5 rounded text-white"
                    style={{
                      backgroundColor:
                        UNIT_STATUS_COLORS[selectedUnit.status],
                    }}
                  >
                    {statusLabel(selectedUnit.status)}
                  </span>
                </h2>

                {(selectedUnit.block || selectedUnit.section) && (
                  <p className="text-sm text-muted-foreground mt-1">
                    {[selectedUnit.block, selectedUnit.section]
                      .filter(Boolean)
                      .join(" · ")}
                  </p>
                )}
              </div>

              {/* Corpo com scroll interno (ocupa o restante da altura) */}
              <div className="flex-1 overflow-y-auto px-6 py-4">
                <div className="space-y-3 text-sm">
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <span className="text-muted-foreground">Categoria</span>
                      <p className="font-medium">
                        {UNIT_CATEGORY_LABELS[cat] ?? cat}
                      </p>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Tipo</span>
                      <p className="font-medium">
                        {UNIT_TYPE_LABELS[selectedUnit.type as UnitType] ??
                          selectedUnit.type}
                      </p>
                    </div>
                    <div>
                      <span className="text-muted-foreground">
                        {selectedUnit.floor === 0 ? "Nível" : "Andar"}
                      </span>
                      <p className="font-medium">
                        {selectedUnit.floor === 0
                          ? "Térreo"
                          : `${selectedUnit.floor}º`}
                      </p>
                    </div>
                    <div>
                      <span className="text-muted-foreground">Área</span>
                      <p className="font-medium">{selectedUnit.area_m2} m²</p>
                    </div>
                    <div className="col-span-2">
                      <span className="text-muted-foreground">Preço</span>
                      <p className="font-medium text-green-700">
                        {new Intl.NumberFormat("pt-BR", {
                          style: "currency",
                          currency: "BRL",
                        }).format(selectedUnit.current_price)}
                      </p>
                    </div>
                  </div>

                  {selectedUnit.status === "reserved" &&
                    selectedUnit.reserved_until && (
                      <div className="p-2 bg-yellow-50 rounded text-yellow-700 text-xs">
                        ⏱ Reserva expira em:{" "}
                        {getTimerLabel(selectedUnit.reserved_until)}
                      </div>
                    )}

                  {selectedUnit.status === "available" && canReserve && (
                    <button
                      type="button"
                      disabled={reserving}
                      className="w-full bg-blue-600 text-white py-2 rounded-md hover:bg-blue-700 transition-colors disabled:opacity-50"
                      onClick={handleReserve}
                    >
                      {reserving ? "Reservando..." : "Reservar Unidade"}
                    </button>
                  )}

                  <div className="border-t my-2" />
                  <FinancialCalculator
                    unit={selectedUnit}
                    development={development}
                    initialLead={
                      leadId != null
                        ? {
                            id: leadId,
                            name: leadName ?? `Lead #${leadId}`,
                          }
                        : undefined
                    }
                    onProposalCreated={() => {
                      setSheetOpen(false);
                    }}
                  />
                </div>
              </div>
            </>
          )}
        </div>
      </Sheet>
    </div>
  );
}
