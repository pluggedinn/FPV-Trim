import { Suspense } from "react";
import { connection } from "next/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ClipPlayer } from "@/components/ClipPlayer";
import { getClip } from "@/lib/data";
import { parseSort, sortQuery } from "@/lib/sort";

type Props = PageProps<"/clip/[day]/[clip]">;

async function Content({ params, searchParams }: Pick<Props, "params" | "searchParams">) {
  await connection();
  const { day, clip: name } = await params;
  const { t, sort, flip } = await searchParams;
  const order = parseSort(sort, flip); // so going back keeps the day's order
  const clip = await getClip(day, name);
  if (!clip) notFound();
  const start = typeof t === "string" && !Number.isNaN(Number(t)) ? Number(t) : null;

  return (
    <main className="mx-auto w-full max-w-6xl p-8">
      <Link href={`/day/${day}${sortQuery(order.key, order.flipped)}`} className="text-sm text-zinc-400 hover:text-zinc-200">← {day}</Link>
      <h1 className="text-2xl font-semibold mt-2 mb-4">{clip.clip}</h1>
      <ClipPlayer clip={clip} start={start} />
    </main>
  );
}

export default function ClipPage({ params, searchParams }: Props) {
  return (
    <Suspense fallback={<main className="p-8 text-zinc-500">Loading…</main>}>
      <Content params={params} searchParams={searchParams} />
    </Suspense>
  );
}
