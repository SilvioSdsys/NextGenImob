import type { Development, Unit } from "@/types/inventory";
import type { DevelopmentLayoutType } from "@/types/inventory";

export interface Filters {
  type: string;
  floor: string;
  block: string;
  section: string;
  category: string;
  minPrice: string;
  maxPrice: string;
  minArea: string;
  maxArea: string;
  status: string;
}

export const emptyFilters = (): Filters => ({
  type: "",
  floor: "",
  block: "",
  section: "",
  category: "",
  minPrice: "",
  maxPrice: "",
  minArea: "",
  maxArea: "",
  status: "",
});

interface Props {
  development: Development;
  units: Unit[];
  filters: Filters;
  onChange: (filters: Filters) => void;
}

export default function UnitFilters({
  development,
  units,
  filters,
  onChange,
}: Props) {
  const layout: DevelopmentLayoutType =
    development.layout_type ?? "vertical";
  const floors = [...new Set(units.map((u) => u.floor))].sort((a, b) => a - b);
  const types = [...new Set(units.map((u) => u.type))].sort();
  const blocks = [
    ...new Set(units.map((u) => u.block).filter(Boolean)),
  ] as string[];
  blocks.sort();
  const sections = [
    ...new Set(units.map((u) => u.section).filter(Boolean)),
  ] as string[];
  sections.sort();
  const categories = [
    ...new Set(units.map((u) => u.category || "apartment").filter(Boolean)),
  ] as string[];
  categories.sort();

  const isVertical = layout === "vertical";
  const isHorizontal = layout === "horizontal";
  const multiBlock = isVertical && blocks.length > 1;

  return (
    <div className="flex flex-wrap gap-2 items-center">
      {multiBlock && (
        <select
          className="border rounded px-2 py-1 text-sm"
          value={filters.block}
          onChange={(e) => onChange({ ...filters, block: e.target.value })}
        >
          <option value="">Todas as torres/blocos</option>
          {blocks.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
        </select>
      )}

      {isVertical && (
        <>
          <select
            className="border rounded px-2 py-1 text-sm"
            value={filters.floor}
            onChange={(e) => onChange({ ...filters, floor: e.target.value })}
          >
            <option value="">Todos os andares</option>
            {floors.map((f) => (
              <option key={f} value={String(f)}>
                {f}º andar
              </option>
            ))}
          </select>
          <select
            className="border rounded px-2 py-1 text-sm"
            value={filters.type}
            onChange={(e) => onChange({ ...filters, type: e.target.value })}
          >
            <option value="">Todos os tipos</option>
            {types.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </>
      )}

      {isHorizontal && (
        <>
          <select
            className="border rounded px-2 py-1 text-sm"
            value={filters.section}
            onChange={(e) =>
              onChange({ ...filters, section: e.target.value })
            }
          >
            <option value="">Todas as quadras</option>
            {sections.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <select
            className="border rounded px-2 py-1 text-sm"
            value={filters.category}
            onChange={(e) =>
              onChange({ ...filters, category: e.target.value })
            }
          >
            <option value="">Todas categorias</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c === "lot"
                  ? "Lote"
                  : c === "house"
                    ? "Casa"
                    : c === "apartment"
                      ? "Apartamento"
                      : c}
              </option>
            ))}
          </select>
          <input
            type="number"
            placeholder="Área mín (m²)"
            className="border rounded px-2 py-1 text-sm w-28"
            value={filters.minArea}
            onChange={(e) =>
              onChange({ ...filters, minArea: e.target.value })
            }
          />
          <input
            type="number"
            placeholder="Área máx (m²)"
            className="border rounded px-2 py-1 text-sm w-28"
            value={filters.maxArea}
            onChange={(e) =>
              onChange({ ...filters, maxArea: e.target.value })
            }
          />
        </>
      )}

      {layout === "mixed" && (
        <select
          className="border rounded px-2 py-1 text-sm"
          value={filters.type}
          onChange={(e) => onChange({ ...filters, type: e.target.value })}
        >
          <option value="">Todos os tipos</option>
          {types.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      )}

      <select
        className="border rounded px-2 py-1 text-sm"
        value={filters.status}
        onChange={(e) => onChange({ ...filters, status: e.target.value })}
      >
        <option value="">Todos os status</option>
        <option value="available">Disponível</option>
        <option value="reserved">Reservado</option>
        <option value="sold">Vendido</option>
        <option value="blocked">Bloqueado</option>
      </select>

      <input
        type="number"
        placeholder="Preço mínimo"
        className="border rounded px-2 py-1 text-sm w-32"
        value={filters.minPrice}
        onChange={(e) => onChange({ ...filters, minPrice: e.target.value })}
      />
      <input
        type="number"
        placeholder="Preço máximo"
        className="border rounded px-2 py-1 text-sm w-32"
        value={filters.maxPrice}
        onChange={(e) => onChange({ ...filters, maxPrice: e.target.value })}
      />

      {Object.values(filters).some(Boolean) && (
        <button
          type="button"
          className="text-xs text-blue-600 hover:underline"
          onClick={() => onChange(emptyFilters())}
        >
          Limpar filtros
        </button>
      )}
    </div>
  );
}
