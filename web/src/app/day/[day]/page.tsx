import { Suspense } from "react";
import { connection } from "next/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Timeline, TimelineLegend } from "@/components/Timeline";
import { bestLap, fastestLaps, getPasses, listClips } from "@/lib/data";
import { fmtTime } from "@/lib/format";

type Props = PageProps<"/day/[day]">;

// The whole day at a glance: fastest laps first, then one row per heat.
async function Content({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  await connection();
  const { day } = await params;
  const { sort } = await searchParams;
  const all = await listClips(day).catch(() => notFound());
  const junk = all.filter((c) => c.junk);
  const clips = all.filter((c) => !c.junk);
  const byBest = sort === "best";
  if (byBest) {
    clips.sort((a, b) => (bestLap(a)?.duration ?? Infinity) - (bestLap(b)?.duration ?? Infinity));
  }
  const top = fastestLaps(clips, 5);
  const passes = await getPasses(day);

  return (
    <main className="mx-auto w-full max-w-6xl p-8">
      <Link href="/" className="text-sm text-zinc-400 hover:text-zinc-200">← days</Link>
      <h1 className="text-2xl font-semibold mt-2 mb-6">
        {day} <span className="text-zinc-500 text-base">· {clips.length} flights</span>
      </h1>

      {top.length > 0 && (
        <section className="mb-8">
          <h2 className="text-sm uppercase tracking-wide text-zinc-500 mb-2">Fastest laps</h2>
          <ol className="flex flex-wrap gap-2">
            {top.map(({ clip, lap }, i) => (
              <li key={`${clip.clip}-${lap.index}`}>
                <Link
                  href={`/clip/${day}/${clip.clip}?t=${Math.max(0, lap.start - 1).toFixed(1)}`}
                  className={`block rounded px-3 py-2 hover:bg-zinc-800 ${i === 0 ? "bg-amber-400/15 ring-1 ring-amber-400/50" : "bg-zinc-900"}`}
                >
                  <div className="font-mono text-lg">{lap.duration.toFixed(2)}s</div>
                  <div className="text-xs text-zinc-500">
                    {clip.clip.slice(-6)} · lap {lap.index} · {fmtTime(lap.start)}
                  </div>
                </Link>
              </li>
            ))}
          </ol>
        </section>
      )}

      {passes && (
        <p className="mb-6 text-sm text-zinc-400">
          Laps are timed at{" "}
          {passes.anchor.picked ? (
            <>your start/finish gate ({passes.anchor.clip.slice(-6)} @ {passes.anchor.t.toFixed(1)}s)</>
          ) : (
            <>a spot picked automatically, not necessarily the start/finish gate</>
          )}
          .{" "}
          <Link href={`/day/${day}/gate`} className="text-sky-400 hover:text-sky-300">
            Check every pass / pick the gate →
          </Link>
        </p>
      )}

      <div className="mb-3"><TimelineLegend /></div>
      <div className="mb-2 flex gap-3 text-sm text-zinc-500">
        sort:
        <Link href={`/day/${day}`} className={byBest ? "hover:text-zinc-300" : "text-zinc-200"}>time</Link>
        <Link href={`/day/${day}?sort=best`} className={byBest ? "text-zinc-200" : "hover:text-zinc-300"}>best lap</Link>
      </div>
      <ul className="flex flex-col gap-3">
        {clips.map((c) => {
          const best = bestLap(c);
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
                    {fmtTime(c.duration)} · {c.laps.length} laps · {crashes} crash{crashes === 1 ? "" : "es"}
                  </div>
                </div>
                <Timeline clip={c} />
                <div className="text-right font-mono text-sm">
                  {best ? `${best.duration.toFixed(2)}s` : <span className="text-zinc-600">no clean lap</span>}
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

export default function DayPage({ params, searchParams }: Props) {
  return (
    <Suspense fallback={<main className="p-8 text-zinc-500">Loading…</main>}>
      <Content params={params} searchParams={searchParams} />
    </Suspense>
  );
}
