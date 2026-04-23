import type { BalloonItem } from "@/types/proposal";

const BRL = (v: number) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(
    v
  );

interface Props {
  value: BalloonItem[];
  onChange: (schedule: BalloonItem[]) => void;
}

export default function BalloonScheduler({ value, onChange }: Props) {
  const addBalloon = () => {
    onChange([...value, { date: "", value: 0 }]);
  };

  const updateBalloon = (
    index: number,
    field: keyof BalloonItem,
    val: string | number
  ) => {
    const updated = value.map((b, i) =>
      i === index ? { ...b, [field]: val } : b
    );
    onChange(updated);
  };

  const removeBalloon = (index: number) => {
    onChange(value.filter((_, i) => i !== index));
  };

  const total = value.reduce((s, b) => s + b.value, 0);

  return (
    <div>
      <div className="flex justify-between items-center mb-1">
        <label className="text-xs text-muted-foreground">
          Balões ({value.length})
          {value.length > 0 && ` — Total: ${BRL(total)}`}
        </label>
        <button
          type="button"
          onClick={addBalloon}
          className="text-xs text-blue-600 hover:underline"
        >
          + Adicionar balão
        </button>
      </div>

      {value.map((balloon, index) => (
        <div key={index} className="flex gap-1 items-center mb-1">
          <input
            type="date"
            value={balloon.date}
            onChange={(e) => updateBalloon(index, "date", e.target.value)}
            className="border rounded px-1 py-0.5 text-xs flex-1"
          />
          <input
            type="number"
            placeholder="Valor R$"
            value={balloon.value || ""}
            onChange={(e) =>
              updateBalloon(index, "value", Number(e.target.value))
            }
            className="border rounded px-1 py-0.5 text-xs w-28"
          />
          <button
            type="button"
            onClick={() => removeBalloon(index)}
            className="text-red-400 hover:text-red-600 text-xs px-1"
          >
            ×
          </button>
        </div>
      ))}
    </div>
  );
}
