import "server-only";
import { spawn, type ChildProcess } from "node:child_process";
import path from "node:path";
import { createInterface } from "node:readline";
import { ANALYZER } from "./analyzer";
import { folderId } from "./data";
import type { Job, JobClip } from "./types";

// One analysis at a time (it already uses every core). It lives in the server,
// so closing or reloading the page doesn't stop it.
interface State {
  job: Job | null;
  child: ChildProcess | null;
  started: number;
}

const state: State = ((globalThis as { trimJob?: State }).trimJob ??= { job: null, child: null, started: 0 });

export function currentJob(): Job | null {
  const { job } = state;
  if (job?.status === "running") job.seconds = Math.round((Date.now() - state.started) / 1000);
  return job;
}

function kill(child: ChildProcess) {
  if (child.pid === undefined) return;
  try {
    // The whole tree: the analyzer's workers and their ffmpeg processes.
    if (process.platform === "win32") spawn("taskkill", ["/pid", String(child.pid), "/T", "/F"]);
    else process.kill(-child.pid, "SIGTERM");
  } catch {
    // already gone
  }
}

export function cancelJob() {
  if (state.job?.status !== "running" || !state.child) return;
  state.job.status = "cancelled";
  kill(state.child);
}

type Message = { type: string; clip?: string; clips?: string[]; error?: string; seconds?: number } & Partial<
  Omit<JobClip, "name" | "error">
>;

function apply(job: Job, m: Message) {
  if (m.type === "start") {
    job.clips = (m.clips ?? []).map((name) => ({
      name, stage: "waiting", percent: 0, duration: 0, events: [],
      junk_reason: "", trim_in: null, trim_out: null, error: "",
    }));
  } else if (m.type === "failed") {
    job.error = m.error ?? "";
  } else if (m.type === "finished") {
    job.seconds = m.seconds ?? job.seconds;
  }
  const clip = job.clips.find((c) => c.name === m.clip);
  if (!clip) return;
  if (m.type === "progress") clip.percent = m.percent ?? clip.percent;
  if (m.type === "found") clip.events = m.events ?? clip.events;
  if (m.type === "clip") {
    if (m.stage && m.stage !== clip.stage) clip.percent = 0;
    clip.stage = m.stage ?? clip.stage;
    clip.duration = m.duration ?? clip.duration;
    clip.error = m.error ?? "";
    if (m.stage === "done") {
      clip.percent = 100;
      clip.events = m.events ?? [];
      clip.junk_reason = m.junk_reason ?? "";
      clip.trim_in = m.trim_in ?? null;
      clip.trim_out = m.trim_out ?? null;
    }
  }
}

// Resolves once the analyzer has added the folder to the library (just before its
// first message), so the folder's page exists by the time the browser asks.
export async function startJob(folder: string): Promise<Job> {
  if (state.job?.status === "running") throw new Error(`Still analyzing ${state.job.name}. Cancel it first.`);
  const job: Job = {
    folder: folderId(folder), name: path.basename(folder), status: "running", error: "", seconds: 0, clips: [],
  };
  // detached: its own process group, so cancel can stop everything it started.
  const child = spawn(ANALYZER, ["run", folder, "--json"], { detached: process.platform !== "win32" });
  state.job = job;
  state.child = child;
  state.started = Date.now();

  let errors = "";
  let ready = () => {};
  const started = new Promise<void>((resolve) => (ready = resolve));
  child.stderr.on("data", (d) => (errors = (errors + d).slice(-2000)));
  createInterface({ input: child.stdout }).on("line", (line) => {
    try {
      apply(job, JSON.parse(line) as Message);
      ready();
    } catch {
      // not one of ours (a library talking on stdout)
    }
  });
  const stop = () => kill(child);
  process.once("exit", stop);
  const end = (code: number | null, why = "") => {
    process.off("exit", stop);
    ready();
    if (job.status !== "running") return;
    job.seconds = Math.round((Date.now() - state.started) / 1000);
    job.status = code === 0 ? "done" : "failed";
    if (code !== 0) job.error ||= why || errors.trim().split("\n").pop() || "the analyzer stopped unexpectedly";
  };
  child.on("error", (e) => end(null, `Couldn't start the analyzer (${e.message}). Run: npm run setup`));
  child.on("close", (code) => end(code));
  await started;
  if (job.status === "failed") throw new Error(job.error);
  return job;
}
