"use client";

import { useEffect, useRef, useState } from "react";
import { Timeline, TimelineLegend } from "./Timeline";
import { fmtTime } from "@/lib/format";
import type { Clip } from "@/lib/types";

const FRAME = 1 / 60;

export function ClipPlayer({ clip, start = null }: { clip: Clip; start?: number | null }) {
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

  return (
    <div className="flex flex-col gap-3">
      <video
        ref={video}
        src={`/api/video/${clip.folder}/${encodeURIComponent(clip.clip)}`}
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
        {clip.osd_read === false && <span className="ml-4 text-amber-500">no readable OSD: trimmed by motion only</span>}
        {clip.junk && <span className="ml-4 text-amber-500">junk: {clip.junk_reason}</span>}
      </div>

      {clip.trim_in !== null && clip.trim_out !== null && (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <a
            href={`/api/export/${clip.folder}/${encodeURIComponent(clip.clip)}`}
            download
            className="rounded bg-sky-600 px-3 py-1.5 font-medium text-white hover:bg-sky-500"
          >
            Export trimmed clip ({fmtTime(clip.trim_out - clip.trim_in)})
          </a>
          <span className="text-zinc-500">Original quality, no re-encoding.</span>
        </div>
      )}
      <ul className="flex flex-wrap gap-2 text-sm">
        {clip.events.map((e, i) => (
          <li key={i}>
            <button
              onClick={() => seek(e.t - 2)}
              title={e.note}
              className="rounded bg-zinc-900 px-2 py-1 font-mono hover:bg-zinc-800"
            >
              {e.kind === "race_start" ? "takeoff" : e.kind} {fmtTime(e.t)}
            </button>
          </li>
        ))}
      </ul>
      <p className="text-xs text-zinc-500">
        <kbd className="rounded bg-zinc-800 px-1">,</kbd> <kbd className="rounded bg-zinc-800 px-1">.</kbd> step a frame,
        with <kbd className="rounded bg-zinc-800 px-1">Shift</kbd> a second;{" "}
        <kbd className="rounded bg-zinc-800 px-1">Space</kbd> plays.
      </p>
    </div>
  );
}
