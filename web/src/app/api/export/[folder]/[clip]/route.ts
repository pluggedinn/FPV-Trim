import { execFile } from "node:child_process";
import { createReadStream } from "node:fs";
import { mkdtemp, rm, stat } from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import { Readable } from "node:stream";
import { promisify } from "node:util";
import type { NextRequest } from "next/server";
import { clipName, getClip, getFolder } from "@/lib/data";

const run = promisify(execFile);

// Cuts trim_in..trim_out out of the original recording and sends it as an .mp4
// download. The streams are copied, not re-encoded, so it's quick and lossless;
// the cut can only start on a keyframe (every second on goggle DVR).
export async function GET(_: NextRequest, ctx: RouteContext<"/api/export/[folder]/[clip]">) {
  const { folder: id, clip: name } = await ctx.params;
  const folder = await getFolder(id);
  const clip = folder ? await getClip(folder, clipName(name)).catch(() => null) : null;
  if (!folder || !clip || clip.trim_in === null || clip.trim_out === null) {
    return new Response("nothing to export", { status: 404 });
  }
  // raw is just the file's name inside the footage folder.
  const source = path.join(folder.path, clip.raw);
  if (path.basename(clip.raw) !== clip.raw) {
    return new Response("bad source", { status: 400 });
  }

  const dir = await mkdtemp(path.join(tmpdir(), "whoopdvr-"));
  const out = path.join(dir, "export.mp4");
  try {
    const { stdout } = await run("ffprobe", [
      "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name", "-of", "csv=p=0", source,
    ]);
    await run("ffmpeg", [
      "-v", "error",
      "-ss", String(clip.trim_in), "-i", source, "-t", (clip.trim_out - clip.trim_in).toFixed(2),
      "-map", "0:v:0", "-map", "0:a?", "-c", "copy",
      // Without this tag Apple players won't open HEVC in an .mp4.
      ...(stdout.includes("hevc") ? ["-tag:v", "hvc1"] : []),
      "-movflags", "+faststart", out,
    ]);
    const { size } = await stat(/*turbopackIgnore: true*/ out);
    const file = createReadStream(/*turbopackIgnore: true*/ out);
    file.once("close", () => void rm(dir, { recursive: true, force: true }));
    return new Response(Readable.toWeb(file) as ReadableStream, {
      headers: {
        "Content-Type": "video/mp4",
        "Content-Length": String(size),
        "Content-Disposition": `attachment; filename*=UTF-8''${encodeURIComponent(clip.clip)}-trimmed.mp4`,
      },
    });
  } catch (e) {
    await rm(dir, { recursive: true, force: true });
    console.error(e);
    return new Response("export failed: see the server log", { status: 500 });
  }
}
