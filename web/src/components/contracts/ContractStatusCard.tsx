import type { Contract } from "@/types/contract";
import { CONTRACT_STATUS_LABELS } from "@/types/contract";

interface Props {
  contract: Contract;
}

export default function ContractStatusCard({ contract }: Props) {
  const statusClass =
    contract.status === "fully_signed"
      ? "bg-green-100 text-green-800"
      : contract.status === "draft"
        ? "bg-gray-100 text-gray-700"
        : contract.status === "cancelled"
          ? "bg-red-100 text-red-700"
          : "bg-blue-100 text-blue-700";

  return (
    <div className="flex items-center gap-2">
      <span
        className={`text-xs px-2 py-1 rounded-full font-medium ${statusClass}`}
      >
        {CONTRACT_STATUS_LABELS[contract.status]}
      </span>
      {contract.pdf_hash && (
        <span className="text-xs text-gray-400">
          SHA: {contract.pdf_hash.slice(0, 8)}...
        </span>
      )}
    </div>
  );
}
