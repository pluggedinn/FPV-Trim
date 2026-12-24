import { stat } from "node:fs/promises";
import path from "node:path";
import { connection, type NextRequest } from "next/server";
import { folderId, videoNames } from "@/lib/data";
import { cancelJob, currentJob, startJob } from "@/lib/jobs";

// GET: the running (or last) analysis. POST {path}: start one. DELETE: cancel it.
export async function GET() {
  await connection(); // live state: never prerender
  return Response.json({ job: currentJob() }, { headers: { "Cache-Control": "no-store" } });
}

export async function POST(req: NextRequest) {
  const body = (await req.json().catch(() => ({}))) as { path?: unknown };
  const fail = (error: string, status = 400) => Response.json({ error }, { status });
  if (typeof body.path !== "string" || !path.isAbsolute(body.path)) return fail("Choose a folder.");
  const folder = path.resolve(/*turbopackIgnore: true*/ body.path);
  try {
    if (!(await stat(/*turbopackIgnore: true*/ folder)).isDirectory()) return fail("That isn't a folder.");
    if ((await videoNames(folder)).length === 0) return fail("No .ts, .mp4 or .mov files directly in that folder.");
  } catch {
    return fail("Can't open that folder.");
  }
  try {
    await startJob(folder);
  } catch (e) {
    return fail((e as Error).message, 409);
  }
  return Response.json({ folder: folderId(folder) });
}

export async function DELETE() {
  cancelJob();
  return Response.json({ job: currentJob() });
}
