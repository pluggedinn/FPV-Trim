import { execFile } from "node:child_process";
import path from "node:path";
import type { NextRequest } from "next/server";
import { safeName } from "@/lib/data";
import type { GateResult } from "@/lib/types";

// The analyzer's own CLI does the work: `whoopdvr gate <day> <clip> <t> --json`.
const WHOOPDVR = path.resolve(/*turbopackIgnore: true*/ process.cwd(), "..", "analyzer", ".venv", "bin", "whoopdvr");

// Body: { clip, t, force? } to pick the start/finish gate, or { clear: true }.
export async function POST(req: NextRequest, ctx: RouteContext<"/api/gate/[day]">) {
  const { day } = await ctx.params;
  const body = await req.json().catch(() => ({}));
  let args: string[];
  try {
    if (body.clear) {
      args = ["gate", safeName(day), "--clear", "--json"];
    } else {
      const t = Number(body.t);
      if (!Number.isFinite(t) || t < 0) throw new Error("bad time");
      args = ["gate", safeName(day), safeName(String(body.clip)), t.toFixed(2), "--json"];
      if (body.force) args.push("--force");
    }
  } catch {
    return Response.json({ ok: false, warnings: ["Bad request."] } satisfies GateResult, { status: 400 });
  }

  const result = await new Promise<GateResult>((resolve) => {
    // Exits 1 when the pick looks wrong; the JSON on stdout says why.
    execFile(WHOOPDVR, args, { timeout: 120_000 }, (err, stdout, stderr) => {
      try {
        resolve(JSON.parse(stdout.trim().split("\n").pop() ?? ""));
      } catch {
        resolve({ ok: false, warnings: [`Analyzer failed: ${(stderr || String(err)).slice(-500)}`] });
      }
    });
  });
  return Response.json(result);
}
