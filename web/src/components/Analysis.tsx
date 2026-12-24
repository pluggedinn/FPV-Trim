"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Timeline } from "./Timeline";
import { fmtTime } from "@/lib/format";
import type { Job, JobClip } from "@/lib/types";

const STAGE = { waiting: "waiting", preview: "making preview", reading: "reading", done: "done", error: "failed" };

const count = (c: JobClip, kind: string) => c.events.filter((e) => e.kind === kind).length;

function findings(c: JobClip): string {
  if (c.stage === "error") return c.error;
  if (c.junk_reason) return `junk: ${c.junk_reason}`;
  const parts = [`${count(c, "arm")} arm`, `${count(c, "disarm")} disarm`, `${count(c, "crash")} crash`];
  if (c.trim_in !== null && c.trim_out !== null) parts.push(`keep ${fmtTime(c.trim_out - c.trim_in)}`);
  return c.events.length || c.stage === "done" ? parts.join(" · ") : "";
}

function Row({ clip, folder, running }: { clip: JobClip; folder: string; running: boolean }) {
  const body = (
    <div className="grid grid-cols-[13rem_9rem_1fr] items-center gap-4 rounded bg-zinc-900 px-4 py-2">
      <div className="truncate font-medium">{clip.name}</div>
      <div className="text-xs text-zinc-400">
        {STAGE[clip.stage]}
        {(clip.stage === "preview" || clip.stage === "reading") && ` ${clip.percent}%`}
        {running && clip.stage !== "waiting" && clip.stage !== "done" && clip.stage !== "error" && (
          <div className="mt-1 h-1 rounded bg-zinc-800">
            <div className="h-1 rounded bg-sky-500 transition-all" style={{ width: `${clip.percent}%` }} />
          </div>
        )}
      </div>
      <div className="min-w-0">
        {clip.duration > 0 && !clip.junk_reason && (
          // What has been found so far, drawn on the clip's whole length.
          <Timeline
            height="h-4"
            clip={{
              duration: clip.duration,
              trim_in: clip.trim_in,
              trim_out: clip.trim_out,
              motion: null,
              events: clip.events.map((e) => ({ ...e, confidence: 1, detector: "", note: "" })),
            }}
          />
        )}
        <div className={`truncate text-xs ${clip.stage === "error" ? "text-amber-300" : "text-zinc-500"}`}>
          {findings(clip)}
        </div>
      </div>
    </div>
  );
  return clip.stage === "done" ? (
    <Link href={`/clip/${folder}/${encodeURIComponent(clip.name)}`} className="block hover:brightness-125">
      {body}
    </Link>
  ) : (
    body
  );
}

/** Live view of the analysis of one folder; refreshes the page when it ends. */
export function Analysis({ folder }: { folder: string }) {
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    let wasRunning = false;
    const poll = async () => {
      try {
        const { job } = (await (await fetch("/api/job", { cache: "no-store" })).json()) as { job: Job | null };
        if (stopped) return;
        const mine = job?.folder === folder ? job : null;
        setJob(mine);
        if (wasRunning && mine?.status !== "running") router.refresh();
        wasRunning = mine?.status === "running";
      } catch {
        // server restarting: try again
      }
      if (!stopped) timer = setTimeout(poll, 1000);
    };
    void poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [folder, router]);

  if (!job) return null;
  const running = job.status === "running";
  const done = job.clips.filter((c) => c.stage === "done" || c.stage === "error").length;
  const failed = job.clips.filter((c) => c.stage === "error");

  if (job.status === "done" && failed.length === 0) {
    return <p className="mb-4 text-sm text-emerald-300">Analyzed {done} clips in {job.seconds}s.</p>;
  }
  return (
    <section className="mb-8">
      <div className="mb-3 flex items-center gap-4 text-sm">
        <span className="font-medium">
          {running ? "Analyzing" : job.status === "cancelled" ? "Cancelled" : job.status === "failed" ? "Failed" : "Finished"}
          {job.clips.length > 0 && `: ${done} of ${job.clips.length} clips`} · {job.seconds}s
        </span>
        {running && (
          <button
            onClick={() => void fetch("/api/job", { method: "DELETE" })}
            className="rounded border border-zinc-700 px-3 py-1 hover:bg-zinc-800"
          >
            Cancel
          </button>
        )}
        {job.error && <span className="text-amber-300">{job.error}</span>}
      </div>
      <ul className="flex flex-col gap-2">
        {(running ? job.clips : failed).map((c) => (
          <li key={c.name}>
            <Row clip={c} folder={folder} running={running} />
          </li>
        ))}
      </ul>
    </section>
  );
}
