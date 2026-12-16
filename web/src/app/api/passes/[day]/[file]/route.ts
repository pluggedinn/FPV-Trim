import { readFile } from "node:fs/promises";
import path from "node:path";
import type { NextRequest } from "next/server";
import { DATA_DIR, safeName } from "@/lib/data";

// Still frames of gate passes, from data/<day>/passes/.
export async function GET(_: NextRequest, ctx: RouteContext<"/api/passes/[day]/[file]">) {
  const { day, file } = await ctx.params;
  try {
    if (!file.endsWith(".jpg")) throw new Error("not a frame");
    const p = path.join(DATA_DIR, safeName(day), "passes", safeName(file));
    const img = await readFile(/*turbopackIgnore: true*/ p);
    return new Response(img, { headers: { "Content-Type": "image/jpeg", "Cache-Control": "no-cache" } });
  } catch {
    return new Response("not found", { status: 404 });
  }
}
