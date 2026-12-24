"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { analyze } from "@/lib/analyze";

/** "Choose folder…": the system's folder dialog, then analysis starts. */
export function FolderPicker() {
  const router = useRouter();
  const [choosing, setChoosing] = useState(false);
  const [manual, setManual] = useState(false); // no system dialog: type the path
  const [typed, setTyped] = useState("");
  const [error, setError] = useState("");

  const start = async (path: string) => {
    const result = await analyze(path);
    if ("error" in result) setError(result.error);
    else router.push(`/folder/${result.folder}`);
  };

  const choose = async () => {
    setError("");
    setChoosing(true);
    try {
      const res = await fetch("/api/choose", { method: "POST" });
      const picked = (await res.json()) as { path?: string; unavailable?: boolean };
      if (picked.unavailable) setManual(true);
      else if (picked.path) await start(picked.path);
    } catch {
      setError("Couldn't reach the server.");
    } finally {
      setChoosing(false);
    }
  };

  return (
    <div>
      <button
        onClick={choose}
        disabled={choosing}
        className="rounded bg-sky-600 px-4 py-2 font-medium text-white hover:bg-sky-500 disabled:opacity-60"
      >
        {choosing ? "Waiting for the folder window…" : "Choose folder…"}
      </button>
      {manual && (
        <form
          className="mt-3 flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            setError("");
            void start(typed.trim());
          }}
        >
          <input
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder="Couldn't open a folder window. Paste the folder's full path."
            aria-label="Folder path"
            className="min-w-0 flex-1 rounded bg-zinc-900 px-3 py-1.5 font-mono text-sm"
          />
          <button className="rounded bg-zinc-800 px-3 text-sm hover:bg-zinc-700">Analyze</button>
        </form>
      )}
      {error && <p className="mt-2 text-sm text-amber-300">{error}</p>}
    </div>
  );
}
