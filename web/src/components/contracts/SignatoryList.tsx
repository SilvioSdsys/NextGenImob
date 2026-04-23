import type { Signatory } from "@/types/contract";

interface Props {
  signatories: Signatory[];
}

const ROLE_LABELS: Record<string, string> = {
  buyer: "Comprador",
  developer: "Incorporadora",
  spouse: "Cônjuge",
};

export default function SignatoryList({ signatories }: Props) {
  if (signatories.length === 0) return null;
  return (
    <div>
      <p className="text-sm font-medium mb-2">Signatários:</p>
      <div className="space-y-2">
        {signatories.map((sig, i) => (
          <div
            key={i}
            className="flex items-center justify-between text-sm"
          >
            <div>
              <span className="font-medium">{sig.name}</span>
              <span className="text-gray-400 ml-2 text-xs">{sig.email}</span>
              <span className="text-gray-400 ml-2 text-xs capitalize">
                ({ROLE_LABELS[sig.role] ?? sig.role})
              </span>
            </div>
            <span
              className={
                sig.signed_at ? "text-green-600" : "text-gray-400"
              }
            >
              {sig.signed_at
                ? `✅ ${new Date(sig.signed_at).toLocaleDateString("pt-BR")}`
                : "⏳ Aguardando"}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
