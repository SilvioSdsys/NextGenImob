export type UnitStatus = "available" | "reserved" | "sold" | "blocked";
export type UnitType =
  | "studio"
  | "1br"
  | "2br"
  | "3br"
  | "4br"
  | "penthouse"
  | "commercial";
export type DevelopmentStatus =
  | "planning"
  | "pre_launch"
  | "launched"
  | "construction"
  | "delivered";

export type DevelopmentLayoutType = "vertical" | "horizontal" | "mixed";
export type UnitCategoryType =
  | "apartment"
  | "house"
  | "lot"
  | "commercial"
  | "penthouse";

export interface Development {
  id: number;
  name: string;
  description?: string;
  address: string;
  city: string;
  state: string;
  status: DevelopmentStatus;
  layout_type?: DevelopmentLayoutType;
  total_units: number;
  floor_plan_image_url?: string;
  cover_image_url?: string;
  min_entry_percent: number;
  max_discount_percent: number;
  launch_date?: string;
  delivery_date?: string;
  created_at?: string;
}

export interface Unit {
  id: number;
  development_id: number;
  floor: number;
  unit_number: string;
  block?: string | null;
  section?: string | null;
  category?: UnitCategoryType | string;
  type: UnitType;
  area_m2: number;
  base_price: number;
  current_price: number;
  status: UnitStatus;
  reserved_until?: string;
  reserved_by?: number;
  floor_plan_x?: number;
  floor_plan_y?: number;
  floor_plan_width?: number;
  floor_plan_height?: number;
}

export interface WSInventoryEvent {
  type: "unit_updated" | "unit_reserved" | "unit_released" | "pong";
  unit_id?: number;
  development_id?: number;
  new_status?: UnitStatus;
  reserved_until?: string;
  reserved_by_name?: string;
  current_price?: number;
}

export const UNIT_STATUS_COLORS: Record<UnitStatus, string> = {
  available: "#22C55E",
  reserved: "#EAB308",
  sold: "#EF4444",
  blocked: "#6B7280",
};

export const UNIT_TYPE_LABELS: Record<UnitType, string> = {
  studio: "Studio",
  "1br": "1 Quarto",
  "2br": "2 Quartos",
  "3br": "3 Quartos",
  "4br": "4 Quartos",
  penthouse: "Cobertura",
  commercial: "Comercial",
};

export const UNIT_CATEGORY_LABELS: Record<string, string> = {
  apartment: "Apartamento",
  house: "Casa",
  lot: "Lote",
  commercial: "Comercial",
  penthouse: "Cobertura",
};

/** Rótulo amigável na célula (lotes/casas por quadra). */
export function unitDisplayLabel(unit: Unit): string {
  const cat = unit.category || "apartment";
  if (cat === "lot") {
    const m = unit.unit_number.match(/^Q(\d+)-L(\d+)$/i);
    if (m) return `Lote ${parseInt(m[2], 10)}`;
  }
  if (cat === "house") {
    const m = unit.unit_number.match(/^Q(\d+)-C(\d+)$/i);
    if (m) return `Casa ${parseInt(m[2], 10)}`;
  }
  return unit.unit_number;
}
