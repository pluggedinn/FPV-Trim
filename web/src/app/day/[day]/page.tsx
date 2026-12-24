import { Suspense } from "react";
import { connection } from "next/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Timeline, TimelineLegend } from "@/components/Timeline";
import { listClips } from "@/lib/data";
import { fmtTime } from "@/lib/format";

type Props = PageProps<"/day/[day]">;

// The whole day at a glance: one row per flight.
async function Content({ params }: Pick<Props, "params">) {
  await connection();
  const { day } = await params;
  const all = await listClips(day).catch(() => notFound());
  const junk = all.filter((c) => c.junk);
  const clips = all.filter((c) => !c.junk);

  return (
    <main className="mx-auto w-full max-w-6xl p-8">
      <Link href="/" className="text-sm text-zinc-400 hover:text-zinc-200">← days</Link>
      <h1 className="text-2xl font-semibold mt-2 mb-6">
        {day} <span className="text-zinc-500 text-base">· {clips.length} flights</span>
      </h1>

      <div className="mb-3"><TimelineLegend /></div>
      <ul className="flex flex-col gap-3">
        {clips.map((c) => {
          const kept = c.trim_in !== null && c.trim_out !== null ? c.trim_out - c.trim_in : null;
          const crashes = c.events.filter((e) => e.kind === "crash").length;
          return (
            <li key={c.clip}>
              <Link
                href={`/clip/${day}/${c.clip}`}
                className="grid grid-cols-[14rem_1fr_8rem] items-center gap-4 rounded bg-zinc-900 px-4 py-3 hover:bg-zinc-800"
              >
                <div>
                  <div className="font-medium truncate">{c.clip}</div>
                  <div className="text-xs text-zinc-500">
                    {fmtTime(c.duration)}{c.osd_read === false && " · motion only"} · {crashes} crash{crashes === 1 ? "" : "es"}
                  </div>
                </div>
                <Timeline clip={c} />
                <div className="text-right font-mono text-sm">
                  {kept !== null ? `keep ${fmtTime(kept)}` : <span className="text-zinc-600">no trim</span>}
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

export default function DayPage({ params }: Props) {
  return (
    <Suspense fallback={<main className="p-8 text-zinc-500">Loading…</main>}>
      <Content params={params} />
    </Suspense>
  );
}
