import { Suspense } from "react";
import { connection } from "next/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Timeline, TimelineLegend } from "@/components/Timeline";
import { Analysis } from "@/components/Analysis";
import { AnalyzeButton } from "@/components/AnalyzeButton";
import { Refresh } from "@/components/Refresh";
import { getFolder, listClips } from "@/lib/data";
import { currentJob } from "@/lib/jobs";
import { fmtTime } from "@/lib/format";
import { crashCount, parseSort, sortClips, SORTS, sortQuery, type SortKey } from "@/lib/sort";

type Props = PageProps<"/folder/[folder]">;

// One folder (a day of flying) at a glance: one row per flight.
async function Content({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  await connection();
  const { folder: id } = await params;
  const folder = await getFolder(id);
  if (!folder) notFound();
  const job = currentJob();
  const running = job?.folder === folder.id && job.status === "running";
  const waiting = folder.videos - folder.analyzed;
  const { sort, flip } = await searchParams;
  const { key, flipped } = parseSort(sort, flip);
  const all = await listClips(folder);
  const junk = all.filter((c) => c.junk);
  const clips = sortClips(all.filter((c) => !c.junk), key, flipped);

  return (
    <main className="mx-auto w-full max-w-6xl p-8">
      <Refresh />
      <Link href="/" className="text-sm text-zinc-400 hover:text-zinc-200">← folders</Link>
      <h1 className="text-2xl font-semibold mt-2">
        {folder.name} {!running && <span className="text-zinc-500 text-base">· {clips.length} flights</span>}
      </h1>
      <p className="mb-6 truncate font-mono text-xs text-zinc-600">{folder.path}</p>

      {!folder.exists && (
        <p className="mb-6 text-amber-300">Can&apos;t find this folder. Was it moved, or is the drive unplugged?</p>
      )}
      {!running && waiting > 0 && (
        <div className="mb-6">
          <AnalyzeButton path={folder.path} label={`Analyze ${waiting} new video${waiting === 1 ? "" : "s"}`} />
        </div>
      )}
      <Analysis folder={folder.id} />

      {(running || clips.length > 0) && <div className="mb-3"><TimelineLegend /></div>}
      {!running && clips.length > 0 && (<nav className="mb-3 flex flex-wrap items-center gap-2 text-sm">
        <span className="text-zinc-500">sort by</span>
        {(Object.keys(SORTS) as SortKey[]).map((k) => (
          <Link
            key={k}
            href={`/folder/${folder.id}${sortQuery(k, false)}`}
            className={`rounded px-2 py-1 ${k === key ? "bg-zinc-700 text-zinc-100" : "text-zinc-400 hover:text-zinc-200"}`}
          >
            {SORTS[k].label}
          </Link>
        ))}
        <Link
          href={`/folder/${folder.id}${sortQuery(key, !flipped)}`}
          title="Reverse the order"
          className="ml-2 rounded border border-zinc-700 px-2 py-1 text-zinc-300 hover:bg-zinc-800"
        >
          ↕ {SORTS[key].directions[flipped ? 1 : 0]}
        </Link>
      </nav>)}
      <ul className="flex flex-col gap-3">
        {!running && clips.map((c) => {
          const crashes = crashCount(c);
          return (
            <li key={c.clip}>
              <Link
                href={`/clip/${folder.id}/${encodeURIComponent(c.clip)}${sortQuery(key, flipped)}`}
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
                  {SORTS[key].show(c)}
                </div>
              </Link>
            </li>
          );
        })}
      </ul>
      {!running && junk.length > 0 && (
        <details className="mt-8 text-sm text-zinc-500">
          <summary className="cursor-pointer">{junk.length} junk clips hidden</summary>
          <ul className="mt-2 flex flex-col gap-1">
            {junk.map((c) => (
              <li key={c.clip}>
                <Link href={`/clip/${folder.id}/${encodeURIComponent(c.clip)}`} className="hover:text-zinc-300">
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

export default function FolderPage({ params, searchParams }: Props) {
  return (
    <Suspense fallback={<main className="p-8 text-zinc-500">Loading…</main>}>
      <Content params={params} searchParams={searchParams} />
    </Suspense>
  );
}
