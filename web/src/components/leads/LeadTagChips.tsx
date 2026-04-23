import { tagColor } from "../../lib/leads-utils";

interface LeadTagChipsProps {
  tags: string[];
  max?: number;
}

export function LeadTagChips({ tags, max = 3 }: LeadTagChipsProps) {
  if (!tags?.length) return null;
  const show = tags.slice(0, max);
  const rest = tags.length - max;

  return (
    <div className="flex flex-wrap gap-1">
      {show.map((tag) => (
        <span
          key={tag}
          className={`inline max-w-[80px] truncate rounded px-1.5 py-0.5 text-xs font-medium ${tagColor(tag)}`}
        >
          #{tag}
        </span>
      ))}
      {rest > 0 && (
        <span className="text-xs text-slate-500">+{rest}</span>
      )}
    </div>
  );
}
