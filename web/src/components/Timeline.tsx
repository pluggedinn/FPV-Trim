import type { Clip, EventKind, MotionCurve } from "@/lib/types";

const COLORS: Record<EventKind, string> = {
  arm: "bg-sky-400",
  disarm: "bg-sky-700",
  race_start: "bg-white",
  crash: "bg-red-500",
};

// What the colours on the timeline mean. Keep in sync with COLORS.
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
      {tick(COLORS.race_start, "takeoff")}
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

// A bar for the whole clip: dimmed outside the trim, events as ticks.
// Pure markup so it works in server components (day grid) and client ones (player).
export function Timeline({
  clip,
  current,
  onSeek,
  height = "h-6",
}: {
  clip: Pick<Clip, "duration" | "trim_in" | "trim_out" | "events" | "motion">;
  current?: number;
  onSeek?: (t: number) => void;
  height?: string;
}) {
  const pct = (t: number) => `${(t / clip.duration) * 100}%`;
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
