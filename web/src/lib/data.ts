import "server-only";
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import type { Clip, ClipEvents, MotionCurve } from "./types";

// web/ lives next to data/ in the repo root.
export const DATA_DIR = path.resolve(/*turbopackIgnore: true*/ process.cwd(), "..", "data");

// Day and clip names come from the URL: only allow plain folder names.
export function safeName(name: string): string {
  if (!/^[\w.-]+$/.test(name) || name.startsWith(".")) throw new Error("bad name");
  return name;
}

async function dirs(p: string): Promise<string[]> {
  try {
    const entries = await readdir(p, { withFileTypes: true });
    return entries.filter((e) => e.isDirectory()).map((e) => e.name).sort();
  } catch {
    return [];
  }
}

export async function listDays(): Promise<string[]> {
  return (await dirs(DATA_DIR)).reverse(); // newest first
}

export async function listClips(day: string): Promise<Clip[]> {
  const dayDir = path.join(DATA_DIR, safeName(day));
  const clips = await dirs(dayDir);
  const loaded = await Promise.all(clips.map((c) => getClip(day, c)));
  return loaded.filter((c): c is Clip => c !== null);
}

async function readJson<T>(p: string): Promise<T | null> {
  try {
    return JSON.parse(await readFile(p, "utf8")) as T;
  } catch {
    return null;
  }
}

export async function getClip(day: string, clip: string): Promise<Clip | null> {
  const dir = path.join(DATA_DIR, safeName(day), safeName(clip));
  const [events, motion] = await Promise.all([
    readJson<ClipEvents>(path.join(dir, "events.json")),
    readJson<MotionCurve>(path.join(dir, "motion.json")),
  ]);
  return events ? { ...events, motion } : null;
}

export function bestLap(c: ClipEvents) {
  return c.laps.reduce<ClipEvents["laps"][number] | null>(
    (best, l) => (!best || l.duration < best.duration ? l : best),
    null,
  );
}
