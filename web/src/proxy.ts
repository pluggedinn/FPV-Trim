import { NextResponse, type NextRequest } from "next/server";

// This app can read your footage and run programs, so only this computer may talk to
// it. The server listens on 127.0.0.1 only; these checks stop another website
// open in your browser from reaching it anyway.
const LOCAL = new Set(["localhost", "127.0.0.1", "[::1]"]);

const hostname = (url: string) => {
  try {
    return new URL(url).hostname;
  } catch {
    return "";
  }
};

export function proxy(req: NextRequest) {
  const refused = () => new NextResponse("forbidden", { status: 403 });
  // Another name pointing at this machine (DNS rebinding).
  if (!LOCAL.has(hostname(`http://${req.headers.get("host")}`))) return refused();
  // A request made by some other site's page.
  const origin = req.headers.get("origin");
  if (origin && !LOCAL.has(hostname(origin))) return refused();
  if (req.nextUrl.pathname.startsWith("/api/") && req.headers.get("sec-fetch-site") === "cross-site") return refused();
  return NextResponse.next();
}
