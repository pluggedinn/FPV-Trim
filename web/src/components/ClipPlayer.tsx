"use client";

import { useEffect, useRef, useState } from "react";
import { Timeline } from "./Timeline";
import { fmtTime } from "@/lib/format";
import type { Clip } from "@/lib/types";

export function ClipPlayer({ clip }: { clip: Clip }) {
  const video = useRef<HTMLVideoElement>(null);
  const [t, setT] = useState(0);
  const seek = (s: number) => {
    if (video.current) video.current.currentTime = s;
  };

  // Start at the trim-in point. The video can finish loading metadata before
  // React hydrates, so check readyState instead of relying on the event alone.
  useEffect(() => {
    const v = video.current;
    if (!v || clip.trim_in === null) return;
    const start = () => (v.currentTime = clip.trim_in!);
    if (v.readyState >= 1) start();
    else v.addEventListener("loadedmetadata", start, { once: true });
    return () => v.removeEventListener("loadedmetadata", start);
  }, [clip.trim_in]);

  return (
    <div className="flex flex-col gap-3">
      <video
        ref={video}
        src={`/api/video/${clip.day}/${clip.clip}`}
        controls
        className="w-full max-h-[70vh] bg-black rounded"
        onTimeUpdate={(e) => setT(e.currentTarget.currentTime)}
      />
      <Timeline clip={clip} current={t} onSeek={seek} height="h-10" />
      <div className="text-sm text-zinc-400 font-mono">
        {fmtTime(t)} / {fmtTime(clip.duration)}
        {clip.trim_in !== null && clip.trim_out !== null && (
          <span className="ml-4 text-zinc-500">
            trim {fmtTime(clip.trim_in)} – {fmtTime(clip.trim_out)}
          </span>
        )}
        {clip.junk && <span className="ml-4 text-amber-500">junk: {clip.junk_reason}</span>}
      </div>
      <ul className="flex flex-wrap gap-2 text-sm">
        {clip.events.map((e, i) => (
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
      {/* TODO: J/K/L scrubbing, I/O to set trim, F to favorite, jump to next lap/crash */}
    </div>
  );
}
