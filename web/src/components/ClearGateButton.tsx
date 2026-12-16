"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { setGate } from "@/lib/gate";

export function ClearGateButton({ day }: { day: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <span>
      <button
        disabled={busy}
        onClick={async () => {
          setBusy(true);
          const r = await setGate(day, { clear: true });
          setBusy(false);
          if (r.ok) router.refresh();
          else setError(r.warnings.join(" "));
        }}
        className="rounded bg-zinc-800 px-3 py-1 text-zinc-200 hover:bg-zinc-700 disabled:opacity-50"
      >
        {busy ? "Working…" : "Forget my gate, go back to automatic"}
      </button>
      {error && <span className="ml-2 text-amber-300">{error}</span>}
    </span>
  );
}
