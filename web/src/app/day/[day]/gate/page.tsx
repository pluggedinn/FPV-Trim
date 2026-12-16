import { Suspense } from "react";
import { connection } from "next/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ClearGateButton } from "@/components/ClearGateButton";
import { getPasses } from "@/lib/data";

type Props = PageProps<"/day/[day]/gate">;

const img = (day: string, file: string) => `/api/passes/${day}/${file}`;

// Every gate pass of the day side by side: if one doesn't look like the
// others, that lap is wrong.
async function Content({ params }: Pick<Props, "params">) {
  await connection();
  const { day } = await params;
  const passes = await getPasses(day).catch(() => notFound());
  const back = <Link href={`/day/${day}`} className="text-sm text-zinc-400 hover:text-zinc-200">← {day}</Link>;
  if (!passes) {
    return (
      <main className="mx-auto w-full max-w-6xl p-8">
        {back}
        <p className="mt-4 text-zinc-400">No passes yet. Run <code>whoopdvr analyze {day}</code>.</p>
      </main>
    );
  }
  const { anchor } = passes;

  return (
    <main className="mx-auto w-full max-w-6xl p-8">
      {back}
      <h1 className="text-2xl font-semibold mt-2 mb-4">Gate passes</h1>

      <div className="mb-8 flex flex-wrap items-start gap-6">
        {anchor.file && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={img(day, anchor.file)} alt="" className="w-72 rounded ring-2 ring-sky-500" />
        )}
        <div className="max-w-xl text-sm text-zinc-400 flex flex-col gap-3">
          <p className="text-zinc-200">
            {anchor.picked ? "Laps are timed at your start/finish gate" : "Laps are timed at a spot picked automatically"}:{" "}
            <Link href={`/clip/${day}/${anchor.clip}?t=${anchor.t.toFixed(2)}`} className="text-sky-400 hover:text-sky-300">
              {anchor.clip} @ {anchor.t.toFixed(2)}s
            </Link>
            . A lap is about {passes.period.toFixed(1)}s.
          </p>
          <p>
            Every frame below should show the same view. One that doesn&apos;t is a false pass and the laps on both
            sides of it are wrong. Faded frames with a dashed border were estimated from other spots on the track.
          </p>
          <p>
            To pick the gate yourself, open any heat, pause on the frame just before you go through the start/finish
            gate, and press <span className="text-zinc-200">Set start/finish gate</span>.
          </p>
          {anchor.picked && <div><ClearGateButton day={day} /></div>}
        </div>
      </div>

      <ul className="flex flex-col gap-6">
        {passes.clips.map((c) => (
          <li key={c.clip}>
            <Link href={`/clip/${day}/${c.clip}`} className="text-sm font-medium hover:text-sky-300">
              {c.clip} <span className="text-zinc-500">· {c.passes.length} passes</span>
            </Link>
            <div className="mt-2 flex flex-wrap gap-2">
              {c.passes.map((p, i) => (
                <Link
                  key={i}
                  href={`/clip/${day}/${c.clip}?t=${Math.max(0, p.t - 1).toFixed(1)}`}
                  className={`block w-32 rounded hover:ring-2 hover:ring-sky-500 ${p.estimated ? "opacity-50 border border-dashed border-zinc-500" : ""}`}
                >
                  {p.file ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={img(day, p.file)} alt="" className="w-full rounded-t" loading="lazy" />
                  ) : (
                    <div className="aspect-[4/3] bg-zinc-900" />
                  )}
                  <div className="flex justify-between px-1 py-0.5 font-mono text-xs text-zinc-400">
                    <span>{p.t.toFixed(1)}s</span>
                    <span className={p.estimated ? "" : p.score < 0.65 ? "text-amber-400" : ""}>
                      {p.estimated ? "est." : p.score.toFixed(2)}
                    </span>
                  </div>
                </Link>
              ))}
            </div>
          </li>
        ))}
      </ul>
    </main>
  );
}

export default function GatePage({ params }: Props) {
  return (
    <Suspense fallback={<main className="p-8 text-zinc-500">Loading…</main>}>
      <Content params={params} />
    </Suspense>
  );
}
