import { Suspense } from "react";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { connection } from "next/server";
import Link from "next/link";
import { FolderPicker } from "@/components/FolderPicker";
import { Refresh } from "@/components/Refresh";
import { analyzerInstalled } from "@/lib/analyzer";
import { listFolders } from "@/lib/data";
import { currentJob } from "@/lib/jobs";

async function missing(): Promise<string[]> {
  const out = [];
  try {
    await promisify(execFile)("ffmpeg", ["-version"]);
    await promisify(execFile)("ffprobe", ["-version"]);
  } catch {
    out.push("ffmpeg isn't installed, or isn't on your PATH.");
  }
  if (!analyzerInstalled()) out.push("The analyzer isn't installed. In the project folder, run: npm run setup");
  return out;
}

async function Content() {
  await connection();
  const [folders, problems] = await Promise.all([listFolders(), missing()]);
  const job = currentJob();
  return (
    <main className="mx-auto w-full max-w-5xl p-8">
      <Refresh />
      <h1 className="text-2xl font-semibold mb-2">Your footage</h1>
      <p className="mb-6 text-sm text-zinc-400">
        Pick a folder of DVR recordings. Results are saved inside it; the recordings aren&apos;t changed.
      </p>
      {problems.map((p) => (
        <p key={p} className="mb-3 rounded bg-amber-500/10 p-3 text-sm text-amber-200">{p}</p>
      ))}
      <div className="mb-8">
        <FolderPicker />
      </div>
      <ul className="flex flex-col gap-2">
        {folders.map((f) => (
          <li key={f.id}>
            <Link href={`/folder/${f.id}`} className="block rounded bg-zinc-900 px-4 py-3 hover:bg-zinc-800">
              <div className="flex justify-between gap-4">
                <span className="font-medium">{f.name}</span>
                <span className="text-sm text-zinc-400">
                  {job?.folder === f.id && job.status === "running"
                    ? "analyzing…"
                    : !f.exists
                      ? "not found"
                      : `${f.analyzed} of ${f.videos} analyzed`}
                </span>
              </div>
              <div className="truncate font-mono text-xs text-zinc-600">{f.path}</div>
            </Link>
          </li>
        ))}
      </ul>
    </main>
  );
}

export default function Home() {
  return (
    <Suspense fallback={<main className="p-8 text-zinc-500">Loading…</main>}>
      <Content />
    </Suspense>
  );
}
