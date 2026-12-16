"use client";

import { useEffect, useRef, useState } from "react";
import { GatePicker } from "./GatePicker";
import { Timeline, TimelineLegend } from "./Timeline";
import { fmtTime } from "@/lib/format";
import type { Clip, PassManifest } from "@/lib/types";

const FRAME = 1 / 60;

export function ClipPlayer({
  clip,
  start = null,
  anchor = null,
}: {
  clip: Clip;
  start?: number | null;
  anchor?: PassManifest["anchor"] | null;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const [t, setT] = useState(0);
  const seek = (s: number) => {
    if (video.current) video.current.currentTime = Math.min(Math.max(0, s), clip.duration);
  };

  // , and . step one frame; with Shift, one second. Space plays and pauses.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const v = video.current;
      if (!v || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.target instanceof HTMLElement && e.target.closest("input, textarea, button")) return;
      const step = e.shiftKey ? 1 : FRAME;
      if (e.code === "Comma" || e.code === "Period") {
        e.preventDefault();
        v.pause();
        v.currentTime = Math.min(Math.max(0, v.currentTime + (e.code === "Comma" ? -step : step)), clip.duration);
      } else if (e.code === "Space" && e.target !== v) {
        e.preventDefault();
        if (v.paused) void v.play();
        else v.pause();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [clip.duration]);

  // Open at ?t= if given, else at the trim-in point. The video can finish
  // loading metadata before React hydrates, so check readyState as well.
  // Next keeps a page you navigate away from alive but hidden, and re-runs
  // its effects when you come back: only seek for a start point we haven't
  // used yet, so coming back keeps your place.
  const startAt = start ?? clip.trim_in;
  const usedStart = useRef<number | null>(null);
  useEffect(() => {
    const v = video.current;
    if (!v || startAt === null || usedStart.current === startAt) return;
    const go = () => {
      v.currentTime = startAt;
      usedStart.current = startAt;
    };
    if (v.readyState >= 1) go();
    else v.addEventListener("loadedmetadata", go, { once: true });
    return () => v.removeEventListener("loadedmetadata", go);
  }, [startAt]);

  // ...and a hidden page's video keeps playing, so pause it on the way out.
  useEffect(() => {
    const v = video.current;
    return () => v?.pause();
  }, []);

  const clean = clip.laps.filter((l) => !l.crash && !l.estimated);
  const best = clean.length ? Math.min(...clean.map((l) => l.duration)) : null;
  const events = clip.events.filter((e) => e.kind !== "gate");

  return (
    <div className="flex flex-col gap-3">
      <video
        ref={video}
        src={`/api/video/${clip.day}/${clip.clip}`}
        controls
        className="w-full max-h-[70vh] bg-black rounded"
        onTimeUpdate={(e) => setT(e.currentTarget.currentTime)}
        onSeeked={(e) => setT(e.currentTarget.currentTime)}
        onLoadedMetadata={(e) => setT(e.currentTarget.currentTime)}
      />
      <Timeline clip={clip} current={t} onSeek={seek} height="h-10" />
      <TimelineLegend />
      <div className="text-sm text-zinc-400 font-mono">
        {fmtTime(t)} / {fmtTime(clip.duration)}
        {clip.trim_in !== null && clip.trim_out !== null && (
          <span className="ml-4 text-zinc-500">
            trim {fmtTime(clip.trim_in)} – {fmtTime(clip.trim_out)}
          </span>
        )}
        {clip.junk && <span className="ml-4 text-amber-500">junk: {clip.junk_reason}</span>}
      </div>

      <div className="grid gap-6 md:grid-cols-[minmax(0,22rem)_1fr]">
        {clip.laps.length > 0 && (
          <table className="text-sm font-mono">
            <thead className="text-left text-xs text-zinc-500">
              <tr>
                <th className="py-1 font-normal">lap</th>
                <th className="py-1 font-normal text-right">time</th>
                <th className="py-1 font-normal text-right">vs best</th>
                <th className="py-1 font-normal pl-3"></th>
              </tr>
            </thead>
            <tbody>
              {clip.laps.map((l) => {
                const isBest = l.duration === best && !l.crash && !l.estimated;
                const current = t >= l.start && t < l.end;
                return (
                  <tr
                    key={l.index}
                    onClick={() => seek(Math.max(0, l.start - 1))}
                    className={`cursor-pointer hover:bg-zinc-800 ${current ? "bg-zinc-800" : ""}`}
                  >
                    <td className="py-1 pl-1">{l.index}</td>
                    <td className={`py-1 text-right ${isBest ? "text-amber-400" : l.crash || l.estimated ? "text-zinc-500" : ""}`}>
                      {l.duration.toFixed(2)}s
                    </td>
                    <td className="py-1 text-right text-zinc-500">
                      {best !== null && !l.crash && !l.estimated ? (isBest ? "best" : `+${(l.duration - best).toFixed(2)}`) : ""}
                    </td>
                    <td className="py-1 pl-3 text-xs">
                      {l.crash && <span className="text-red-400">crash</span>}
                      {l.estimated && <span className="text-zinc-500">estimated</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
        <ul className="flex flex-wrap content-start gap-2 text-sm">
          {events.map((e, i) => (
            <li key={i}>
              <button
                onClick={() => seek(Math.max(0, e.t - 2))}
                title={e.note}
                className="rounded bg-zinc-900 px-2 py-1 font-mono hover:bg-zinc-800"
              >
                {e.kind} {fmtTime(e.t)}
              </button>
            </li>
          ))}
        </ul>
      </div>
      {!clip.junk && <GatePicker day={clip.day} clip={clip.clip} t={t} anchor={anchor} />}
    </div>
  );
}
