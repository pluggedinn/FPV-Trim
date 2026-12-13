"use client";

import { useEffect, useRef, useState } from "react";
import { Timeline } from "./Timeline";
import { fmtTime } from "@/lib/format";
import type { ClipEvents } from "@/lib/types";

export function ClipPlayer({ clip }: { clip: ClipEvents }) {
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
      </div>
      {/* TODO: J/K/L scrubbing, I/O to set trim, F to favorite, jump to next lap/crash */}
    </div>
  );
}
