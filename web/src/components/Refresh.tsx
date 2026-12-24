"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

// Visited pages stay mounted but hidden; effects run again when one is shown, so
// this keeps it from showing what was true when you left it.
export function Refresh() {
  const router = useRouter();
  useEffect(() => router.refresh(), [router]);
  return null;
}
