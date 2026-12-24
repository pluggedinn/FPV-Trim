import { createReadStream } from "node:fs";
import { stat } from "node:fs/promises";
import path from "node:path";
import { Readable } from "node:stream";
import type { NextRequest } from "next/server";
import { clipName, getFolder, RESULTS } from "@/lib/data";

// Streams the clip's proxy.mp4 with Range support so the browser can seek.
export async function GET(req: NextRequest, ctx: RouteContext<"/api/video/[folder]/[clip]">) {
  const { folder: id, clip } = await ctx.params;
  let file: string;
  let size: number;
  try {
    const folder = await getFolder(id);
    if (!folder) throw new Error("unknown folder");
    file = path.join(folder.path, RESULTS, clipName(clip), "proxy.mp4");
    size = (await stat(/*turbopackIgnore: true*/ file)).size;
  } catch {
    return new Response("not found", { status: 404 });
  }

  const headers = { "Content-Type": "video/mp4", "Accept-Ranges": "bytes" };
  const range = /bytes=(\d*)-(\d*)/.exec(req.headers.get("range") ?? "");
  if (!range) {
    const body = Readable.toWeb(createReadStream(/*turbopackIgnore: true*/ file)) as ReadableStream;
    return new Response(body, { headers: { ...headers, "Content-Length": String(size) } });
  }

  const start = range[1] ? Number(range[1]) : 0;
  const end = range[2] ? Math.min(Number(range[2]), size - 1) : size - 1;
  if (start >= size || start > end) {
    return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${size}` } });
  }
  const body = Readable.toWeb(createReadStream(/*turbopackIgnore: true*/ file, { start, end })) as ReadableStream;
  return new Response(body, {
    status: 206,
    headers: {
      ...headers,
      "Content-Range": `bytes ${start}-${end}/${size}`,
      "Content-Length": String(end - start + 1),
    },
  });
}
