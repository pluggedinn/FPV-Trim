import { fmtTime } from "./format";
import type { Clip } from "./types";

// Ways to order a day's flights. Each has a natural direction; "flip" reverses it.

/** Seconds kept after trimming, or null if the clip couldn't be trimmed. */
export function flyingTime(c: Clip): number | null {
  return c.trim_in !== null && c.trim_out !== null ? c.trim_out - c.trim_in : null;
}

export function crashCount(c: Clip): number {
  return c.events.filter((e) => e.kind === "crash").length;
}

/** Longest stretch in the air without disarming, so without a detected crash. */
export function longestRun(c: Clip): number | null {
  const takeoff = c.events.find((e) => e.kind === "race_start")?.t;
  if (takeoff === undefined) return null;
  let armed: number | null = null;
  let best = 0;
  const end = (t: number) => {
    if (armed !== null) best = Math.max(best, t - Math.max(armed, takeoff));
    armed = null;
  };
  for (const e of c.events) {
    if (e.kind === "arm") armed = e.t;
    if (e.kind === "disarm") end(e.t);
  }
  end(c.trim_out ?? c.duration); // still armed when the recording stopped
  return best || null;
}

const run = (c: Clip) => {
  const s = longestRun(c);
  return s === null ? "–" : `${fmtTime(s)} clean`;
};
const keep = (c: Clip) => {
  const s = flyingTime(c);
  return s === null ? "no trim" : `keep ${fmtTime(s)}`;
};

export const SORTS = {
  run: {
    label: "longest clean run",
    directions: ["longest first", "shortest first"],
    value: longestRun,
    descending: true,
    show: run,
  },
  flying: {
    label: "most flying time",
    directions: ["most first", "least first"],
    value: flyingTime,
    descending: true,
    show: keep,
  },
  crashes: {
    label: "crashes",
    directions: ["fewest first", "most first"],
    value: crashCount,
    descending: false,
    show: (c: Clip) => {
      const n = crashCount(c);
      return `${n} crash${n === 1 ? "" : "es"}`;
    },
  },
  time: {
    label: "time recorded",
    directions: ["oldest first", "newest first"],
    value: (c: Clip): number | string | null => c.clip,
    descending: false,
    show: keep,
  },
};

export type SortKey = keyof typeof SORTS;
const DEFAULT_SORT: SortKey = "run";

export function parseSort(sort: unknown, flip: unknown): { key: SortKey; flipped: boolean } {
  const key = typeof sort === "string" && sort in SORTS ? (sort as SortKey) : DEFAULT_SORT;
  return { key, flipped: flip === "1" };
}

/** The query string that keeps an order, "" for the default. */
export function sortQuery(key: SortKey, flipped: boolean): string {
  const q = new URLSearchParams();
  if (key !== DEFAULT_SORT) q.set("sort", key);
  if (flipped) q.set("flip", "1");
  return q.size ? `?${q}` : "";
}

export function sortClips(clips: Clip[], key: SortKey, flipped: boolean): Clip[] {
  const { value, descending } = SORTS[key];
  const sign = descending !== flipped ? -1 : 1;
  return [...clips].sort((a, b) => {
    const x = value(a);
    const y = value(b);
    // Clips with nothing to compare go last either way.
    if (x === null || y === null) return x === null ? (y === null ? 0 : 1) : -1;
    if (x !== y) return (x < y ? -1 : 1) * sign;
    // Ties: more flying first.
    return (flyingTime(b) ?? 0) - (flyingTime(a) ?? 0);
  });
}
