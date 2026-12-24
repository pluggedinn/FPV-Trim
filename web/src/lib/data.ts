import "server-only";
import { createHash } from "node:crypto";
import { existsSync } from "node:fs";
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import type { Clip, ClipEvents, Folder, MotionCurve } from "./types";

// web/ lives in the repo root, next to analyzer/ and data/.
export const ROOT = path.resolve(/*turbopackIgnore: true*/ process.cwd(), "..");
// The folders that have been opened; written by analyzer/whoopdvr/library.py.
const LIBRARY = path.join(ROOT, "data", "library.json");
export const RESULTS = "whoopdvr-results"; // keep in sync with analyzer/whoopdvr/paths.py
export const VIDEO_EXTS = [".ts", ".mp4", ".mov"];

// Folders are only ever reached through an id from the library, so a URL can't
// name an arbitrary path.
export function folderId(folderPath: string): string {
  return createHash("sha1").update(folderPath).digest("hex").slice(0, 12);
}

/** A clip name from a URL: one path component, nothing hidden. */
export function clipName(param: string): string {
  let name = param;
  try {
    name = decodeURIComponent(param);
  } catch {
    // not encoded after all
  }
  if (!name || name.startsWith(".") || /[/\\\0]/.test(name)) throw new Error("bad name");
  return name;
}

async function readJson<T>(p: string): Promise<T | null> {
  try {
    return JSON.parse(await readFile(/*turbopackIgnore: true*/ p, "utf8")) as T;
  } catch {
    return null;
  }
}

/** The videos directly in a folder, one per clip name. */
export async function videoNames(dir: string): Promise<string[]> {
  const entries = await readdir(/*turbopackIgnore: true*/ dir, { withFileTypes: true });
  const names = entries
    .filter((e) => e.isFile() && !e.name.startsWith(".") && VIDEO_EXTS.includes(path.extname(e.name).toLowerCase()))
    .map((e) => path.parse(e.name).name);
  return [...new Set(names)].sort();
}

async function describe(folderPath: string): Promise<Folder> {
  const videos = await videoNames(folderPath).catch(() => null);
  const results = path.join(folderPath, RESULTS);
  const analyzed = (videos ?? []).filter((v) => existsSync(/*turbopackIgnore: true*/ path.join(results, v, "events.json")));
  return {
    id: folderId(folderPath),
    path: folderPath,
    name: path.basename(folderPath),
    exists: videos !== null,
    videos: videos?.length ?? 0,
    analyzed: analyzed.length,
  };
}

async function library(): Promise<string[]> {
  return ((await readJson<{ path: string }[]>(LIBRARY)) ?? []).map((e) => e.path);
}

export async function listFolders(): Promise<Folder[]> {
  return Promise.all((await library()).reverse().map(describe)); // latest first
}

export async function getFolder(id: string): Promise<Folder | null> {
  const found = (await library()).find((p) => folderId(p) === id);
  return found ? describe(found) : null;
}

export async function getClip(folder: Folder, name: string): Promise<Clip | null> {
  const dir = path.join(folder.path, RESULTS, name);
  const [events, motion] = await Promise.all([
    readJson<ClipEvents>(path.join(dir, "events.json")),
    readJson<MotionCurve>(path.join(dir, "motion.json")),
  ]);
  return events ? { ...events, motion, folder: folder.id } : null;
}

export async function listClips(folder: Folder): Promise<Clip[]> {
  let names: string[];
  try {
    const entries = await readdir(/*turbopackIgnore: true*/ path.join(folder.path, RESULTS), { withFileTypes: true });
    names = entries.filter((e) => e.isDirectory()).map((e) => e.name).sort();
  } catch {
    return [];
  }
  const loaded = await Promise.all(names.map((n) => getClip(folder, n)));
  return loaded.filter((c): c is Clip => c !== null);
}
