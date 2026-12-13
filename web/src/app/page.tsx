import { Suspense } from "react";
import { connection } from "next/server";
import Link from "next/link";
import { listDays } from "@/lib/data";

async function Content() {
  await connection();
  const days = await listDays();
  return (
    <main className="mx-auto w-full max-w-5xl p-8">
      <h1 className="text-2xl font-semibold mb-6">Race days</h1>
      {days.length === 0 ? (
        <p className="text-zinc-400">
          Nothing analyzed yet. Drop footage in <code>raw-dvr/&lt;day&gt;/</code>, then run{" "}
          <code>whoopdvr ingest &lt;day&gt;</code> and <code>whoopdvr analyze &lt;day&gt;</code>.
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {days.map((d) => (
            <li key={d}>
              <Link href={`/day/${d}`} className="block rounded bg-zinc-900 px-4 py-3 hover:bg-zinc-800">
                {d}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}

export default function Home() {
  return (
    <Suspense fallback={<main className="p-8 text-zinc-500">Loading…</main>}>
      <Content  />
    </Suspense>
  );
}
