// Client side of POST /api/job.
export async function analyze(path: string): Promise<{ folder: string } | { error: string }> {
  try {
    const res = await fetch("/api/job", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path }),
    });
    return await res.json();
  } catch {
    return { error: "Couldn't reach the server." };
  }
}
