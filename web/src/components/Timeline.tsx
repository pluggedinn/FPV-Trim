import type { ClipEvents, EventKind } from "@/lib/types";

const COLORS: Record<EventKind, string> = {
  arm: "bg-sky-400",
  disarm: "bg-sky-700",
  race_start: "bg-white",
  gate: "bg-emerald-400",
  crash: "bg-red-500",
};

// A bar for the whole clip: dimmed outside the trim, laps as blocks, events as ticks.
// Pure markup so it works in server components (day grid) and client ones (player).
export function Timeline({
  clip,
  current,
  onSeek,
  height = "h-6",
}: {
  clip: ClipEvents;
  current?: number;
  onSeek?: (t: number) => void;
  height?: string;
}) {
  const pct = (t: number) => `${(t / clip.duration) * 100}%`;
  const best = clip.laps.length ? Math.min(...clip.laps.map((l) => l.duration)) : null;

  return (
    <div
      className={`relative w-full ${height} rounded bg-zinc-800 overflow-hidden ${onSeek ? "cursor-pointer" : ""}`}
      onClick={
        onSeek
          ? (e) => {
              const r = e.currentTarget.getBoundingClientRect();
              onSeek(((e.clientX - r.left) / r.width) * clip.duration);
            }
          : undefined
      }
    >
      {clip.trim_in !== null && (
        <div className="absolute inset-y-0 left-0 bg-black/60" style={{ width: pct(clip.trim_in) }} />
      )}
      {clip.trim_out !== null && (
        <div className="absolute inset-y-0 right-0 bg-black/60" style={{ left: pct(clip.trim_out) }} />
      )}
      {clip.laps.map((l) => (
        <div
          key={l.index}
          title={`Lap ${l.index} – ${l.duration.toFixed(2)}s`}
          className={`absolute inset-y-1 rounded-sm ${l.duration === best ? "bg-amber-400/70" : "bg-emerald-600/40"}`}
          style={{ left: pct(l.start), width: pct(l.end - l.start) }}
        />
      ))}
      {clip.events.map((e, i) => (
        <div
          key={i}
          title={`${e.kind} @ ${e.t.toFixed(2)}s (${e.detector})`}
          className={`absolute inset-y-0 w-0.5 ${COLORS[e.kind]}`}
          style={{ left: pct(e.t) }}
        />
      ))}
      {current !== undefined && (
        <div className="absolute inset-y-0 w-0.5 bg-fuchsia-400" style={{ left: pct(current) }} />
      )}
    </div>
  );
}
