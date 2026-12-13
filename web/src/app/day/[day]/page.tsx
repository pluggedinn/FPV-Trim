import { Suspense } from "react";
import { connection } from "next/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Timeline } from "@/components/Timeline";
import { bestLap, listClips } from "@/lib/data";
import { fmtTime } from "@/lib/format";

// The whole day at a glance: one row per pack, sortable later by best lap.
async function Content({ params }: { params: PageProps<"/day/[day]">["params"] }) {
  await connection();
  const { day } = await params;
  const all = await listClips(day).catch(() => notFound());
  const clips = all.filter((c) => !c.junk);
  const junk = all.filter((c) => c.junk);

  return (
    <main className="mx-auto w-full max-w-6xl p-8">
      <Link href="/" className="text-sm text-zinc-400 hover:text-zinc-200">← days</Link>
      <h1 className="text-2xl font-semibold mt-2 mb-6">
        {day} <span className="text-zinc-500 text-base">· {clips.length} flights</span>
      </h1>
      {/* TODO: sort by best lap / fewest crashes, filter by source, favorites */}
      <ul className="flex flex-col gap-3">
        {clips.map((c) => {
          const best = bestLap(c);
          return (
            <li key={c.clip}>
              <Link
                href={`/clip/${day}/${c.clip}`}
                className="grid grid-cols-[14rem_1fr_7rem] items-center gap-4 rounded bg-zinc-900 px-4 py-3 hover:bg-zinc-800"
              >
                <div>
                  <div className="font-medium truncate">{c.clip}</div>
                  <div className="text-xs text-zinc-500">
                    {c.source} · {fmtTime(c.duration)}
                  </div>
                </div>
                <Timeline clip={c} />
                <div className="text-right font-mono text-sm">
                  {best ? `${best.duration.toFixed(2)}s` : <span className="text-zinc-600">no laps</span>}
                </div>
              </Link>
            </li>
          );
        })}
      </ul>
      {junk.length > 0 && (
        <details className="mt-8 text-sm text-zinc-500">
          <summary className="cursor-pointer">{junk.length} junk clips hidden</summary>
          <ul className="mt-2 flex flex-col gap-1">
            {junk.map((c) => (
              <li key={c.clip}>
                <Link href={`/clip/${day}/${c.clip}`} className="hover:text-zinc-300">
                  {c.clip} · {fmtTime(c.duration)} · {c.junk_reason}
                </Link>
              </li>
            ))}
          </ul>
        </details>
      )}
    </main>
  );
}

export default function DayPage({ params }: PageProps<"/day/[day]">) {
  return (
    <Suspense fallback={<main className="p-8 text-zinc-500">Loading…</main>}>
      <Content params={params} />
    </Suspense>
  );
}
