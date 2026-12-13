import { Suspense } from "react";
import { connection } from "next/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ClipPlayer } from "@/components/ClipPlayer";
import { getClip } from "@/lib/data";

async function Content({ params }: { params: PageProps<"/clip/[day]/[clip]">["params"] }) {
  await connection();
  const { day, clip: name } = await params;
  const clip = await getClip(day, name);
  if (!clip) notFound();

  return (
    <main className="mx-auto w-full max-w-6xl p-8">
      <Link href={`/day/${day}`} className="text-sm text-zinc-400 hover:text-zinc-200">← {day}</Link>
      <h1 className="text-2xl font-semibold mt-2 mb-4">{clip.clip}</h1>
      <ClipPlayer clip={clip} />
      {/* TODO: lap list, event list, "pick reference gate frame" button */}
    </main>
  );
}

export default function ClipPage({ params }: PageProps<"/clip/[day]/[clip]">) {
  return (
    <Suspense fallback={<main className="p-8 text-zinc-500">Loading…</main>}>
      <Content params={params} />
    </Suspense>
  );
}
