import type { ReactNode } from "react";

export default function Layout({ children, embedded }: { children: ReactNode; embedded: boolean }) {
  return (
    <div style={{ minHeight: "100vh", background: "#f3f4f6" }}>
      {embedded && (
        <div
          style={{
            fontSize: 12,
            padding: "6px 16px",
            background: "#eff6ff",
            color: "#1e40af",
            borderBottom: "1px solid #bfdbfe",
          }}
        >
          Modo incorporado (NextGen) — GamConversao mock
        </div>
      )}
      <div style={{ padding: embedded ? 0 : 16 }}>{children}</div>
    </div>
  );
}
