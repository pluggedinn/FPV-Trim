import type { GateResult } from "./types";

// Client side of /api/gate: pick the start/finish gate, or go back to automatic.
export async function setGate(day: string, body: { clip: string; t: number; force?: boolean } | { clear: true }): Promise<GateResult> {
  try {
    const res = await fetch(`/api/gate/${day}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return (await res.json()) as GateResult;
  } catch (e) {
    return { ok: false, warnings: [`Couldn't reach the server: ${e}`] };
  }
}
