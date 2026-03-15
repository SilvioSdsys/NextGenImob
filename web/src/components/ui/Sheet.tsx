import { useEffect } from "react";

interface SheetProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  side?: "left" | "right";
  children: React.ReactNode;
  className?: string;
}

export function Sheet({ open, onOpenChange, side = "right", children, className = "" }: SheetProps) {
  useEffect(() => {
    if (open) document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = "";
    };
  }, [open]);

  if (!open) return null;

  return (
    <>
      <div
        className="fixed inset-0 z-40 bg-black/50"
        aria-hidden
        onClick={() => onOpenChange(false)}
      />
      <div
        className={`fixed top-0 z-50 h-full w-full max-w-lg bg-white shadow-xl md:w-[480px] ${
          side === "right" ? "right-0" : "left-0"
        } ${className}`}
        role="dialog"
        aria-modal="true"
      >
        {children}
      </div>
    </>
  );
}
