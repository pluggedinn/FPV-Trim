"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { analyze } from "@/lib/analyze";

export function AnalyzeButton({ path, label }: { path: string; label: string }) {
  const router = useRouter();
  const [error, setError] = useState("");
  return (
    <span className="flex items-center gap-3">
      <button
        onClick={async () => {
          setError("");
          const result = await analyze(path);
          if ("error" in result) setError(result.error);
          else router.refresh();
        }}
        className="rounded bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-500"
      >
        {label}
      </button>
      {error && <span className="text-sm text-amber-300">{error}</span>}
    </span>
  );
}
