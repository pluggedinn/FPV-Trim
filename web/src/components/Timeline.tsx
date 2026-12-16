import type { Clip, EventKind, MotionCurve } from "@/lib/types";

const COLORS: Record<EventKind, string> = {
  arm: "bg-sky-400",
  disarm: "bg-sky-700",
  race_start: "bg-white",
  gate: "bg-emerald-400",
  crash: "bg-red-500",
};

const LAP = {
  normal: "bg-emerald-600/40",
  best: "bg-amber-400/70",
  crash: "bg-red-700/40",
  estimated: "bg-zinc-500/40",
};

// What the colours on the timeline mean. Keep in sync with COLORS and LAP.
export function TimelineLegend() {
  const block = (cls: string, label: string) => (
    <span className="flex items-center gap-1.5">
      <span className={`inline-block h-3 w-5 rounded-sm ${cls}`} />
      {label}
    </span>
  );
  const tick = (cls: string, label: string) => (
    <span className="flex items-center gap-1.5">
      <span className={`inline-block h-3 w-0.5 ${cls}`} />
      {label}
    </span>
  );
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-zinc-400">
      {block(LAP.best, "best lap of the heat")}
      {block(LAP.normal, "lap")}
      {block(LAP.crash, "lap with a crash")}
      {block(LAP.estimated, "estimated lap")}
      {tick(COLORS.race_start, "takeoff")}
      {tick(COLORS.gate, "gate pass")}
      {tick(COLORS.crash, "crash")}
      {tick(COLORS.arm, "arm")}
      {tick(COLORS.disarm, "disarm")}
      {block("bg-zinc-600/50", "grey hills: how much the picture moves")}
      {block("bg-zinc-950 ring-1 ring-zinc-700", "dark ends: trimmed off")}
    </div>
  );
}

// Motion as a faint area chart behind everything: flat = sitting still.
function MotionArea({ motion, duration }: { motion: MotionCurve; duration: number }) {
  const max = Math.max(20, ...motion.values);
  const pts = motion.values.map((v, i) => `${((i * motion.step) / duration) * 1000},${100 - (v / max) * 100}`);
  return (
    <svg className="absolute inset-0 h-full w-full" viewBox="0 0 1000 100" preserveAspectRatio="none">
      <polygon points={`0,100 ${pts.join(" ")} ${(motion.values.length * motion.step / duration) * 1000},100`} className="fill-zinc-600/50" />
    </svg>
  );
}

// A bar for the whole clip: dimmed outside the trim, laps as blocks, events as ticks.
// Pure markup so it works in server components (day grid) and client ones (player).
export function Timeline({
  clip,
  current,
  onSeek,
  height = "h-6",
}: {
  clip: Clip;
  current?: number;
  onSeek?: (t: number) => void;
  height?: string;
}) {
  const pct = (t: number) => `${(t / clip.duration) * 100}%`;
  const clean = clip.laps.filter((l) => !l.crash && !l.estimated);
  const best = clean.length ? Math.min(...clean.map((l) => l.duration)) : null;
  const lapColor = (l: Clip["laps"][number]) =>
    l.crash ? LAP.crash : l.estimated ? LAP.estimated : l.duration === best ? LAP.best : LAP.normal;
  const lapTitle = (l: Clip["laps"][number]) =>
    `Lap ${l.index} – ${l.duration.toFixed(2)}s${l.crash ? " (crash)" : ""}${l.estimated ? " (estimated)" : ""}`;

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
      {clip.motion && <MotionArea motion={clip.motion} duration={clip.duration} />}
      {clip.trim_in !== null && (
        <div className="absolute inset-y-0 left-0 bg-black/60" style={{ width: pct(clip.trim_in) }} />
      )}
      {clip.trim_out !== null && (
        <div className="absolute inset-y-0 right-0 bg-black/60" style={{ left: pct(clip.trim_out) }} />
      )}
      {clip.laps.map((l) => (
        <div
          key={l.index}
          title={lapTitle(l)}
          className={`absolute inset-y-1 rounded-sm ${lapColor(l)}`}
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
