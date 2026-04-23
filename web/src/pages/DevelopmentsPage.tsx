import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import type { Development } from "@/types/inventory";

export default function DevelopmentsPage() {
  const [developments, setDevelopments] = useState<Development[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<Development[]>("/developments/", { params: { page: 1, page_size: 50 } })
      .then((res) => setDevelopments(Array.isArray(res.data) ? res.data : []))
      .catch(() => setDevelopments([]))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-8">Carregando empreendimentos...</div>;

  return (
    <div className="p-6">
      <h1 className="text-2xl font-bold mb-4">Empreendimentos</h1>
      <p className="text-muted-foreground mb-4">
        Clique em um empreendimento para abrir o espelho de vendas.
      </p>
      <div className="grid gap-3">
        {developments.length === 0 ? (
          <p className="text-muted-foreground">Nenhum empreendimento cadastrado.</p>
        ) : (
          developments.map((dev) => (
            <Link
              key={dev.id}
              to={`/inventory/${dev.id}`}
              className="block p-4 border rounded-lg hover:bg-zinc-50 transition-colors"
            >
              <div className="font-medium">{dev.name}</div>
              <div className="text-sm text-muted-foreground">
                {dev.address}, {dev.city}/{dev.state} · {dev.total_units} unidades
              </div>
            </Link>
          ))
        )}
      </div>
    </div>
  );
}
