"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { setGate } from "@/lib/gate";
import type { GateResult, PassManifest } from "@/lib/types";

// Pick the start/finish gate at the current frame. The analyzer checks the
// pick against the whole day and recomputes every lap (a couple of seconds).
export function GatePicker({
  day,
  clip,
  t,
  anchor,
}: {
  day: string;
  clip: string;
  t: number;
  anchor: PassManifest["anchor"] | null;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [, startTransition] = useTransition();
  const [result, setResult] = useState<(GateResult & { t: number }) | null>(null);

  const send = async (at: number, force = false) => {
    setBusy(true);
    const r = await setGate(day, { clip, t: at, force });
    setResult({ ...r, t: at });
    setBusy(false);
    if (r.ok) startTransition(() => router.refresh());
  };

  const here = anchor?.picked && anchor.clip === clip;
  return (
    <section className="rounded border border-zinc-800 p-4 text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <button
          onClick={() => send(t)}
          disabled={busy}
          className="rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500 disabled:opacity-50"
        >
          {busy ? "Checking…" : `Set start/finish gate at ${t.toFixed(2)}s`}
        </button>
        <span className="text-zinc-500">
          Pause on the frame just before you go through, with the gate big and centred.{" "}
          <kbd className="rounded bg-zinc-800 px-1">,</kbd> <kbd className="rounded bg-zinc-800 px-1">.</kbd> step a
          frame, with <kbd className="rounded bg-zinc-800 px-1">Shift</kbd> a second;{" "}
          <kbd className="rounded bg-zinc-800 px-1">Space</kbd> plays.
        </span>
      </div>
      <p className="mt-2 text-zinc-500">
        Laps now timed at:{" "}
        {anchor?.picked ? (
          <>your gate, {here ? "in this clip" : anchor.clip.slice(-6)} @ {anchor.t.toFixed(2)}s</>
        ) : (
          <>an automatically picked spot</>
        )}{" "}
        ·{" "}
        <Link href={`/day/${day}/gate`} className="text-sky-400 hover:text-sky-300">
          check every pass →
        </Link>
      </p>

      {result && !result.ok && (
        <div className="mt-3 rounded bg-amber-500/10 p-3 text-amber-200">
          <p className="font-medium">Not saved: this frame might not time laps well.</p>
          <ul className="mt-1 list-disc pl-5">
            {result.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
          <button
            onClick={() => send(result.t, true)}
            disabled={busy}
            className="mt-2 rounded bg-zinc-800 px-3 py-1 text-zinc-200 hover:bg-zinc-700 disabled:opacity-50"
          >
            Use it anyway
          </button>
        </div>
      )}
      {result?.ok && (
        <div className="mt-3 rounded bg-emerald-500/10 p-3 text-emerald-200">
          Saved. Laps are now timed at {result.t.toFixed(2)}s of this clip:{" "}
          {result.clips?.reduce((n, c) => n + c.laps, 0)} laps across {result.clips?.length} heats.{" "}
          <Link href={`/day/${day}/gate`} className="underline">
            Check that every pass is the same gate →
          </Link>
          {result.warnings.length > 0 && <p className="mt-1 text-amber-200">{result.warnings.join(" ")}</p>}
        </div>
      )}
    </section>
  );
}
