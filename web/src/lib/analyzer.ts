import "server-only";
import { existsSync } from "node:fs";
import path from "node:path";
import { ROOT } from "./data";

/** The analyzer's command line tool, in the virtualenv that setup creates. */
export const ANALYZER =
  process.env.FPVTRIM ??
  path.join(
    ROOT,
    "analyzer",
    ".venv",
    process.platform === "win32" ? path.join("Scripts", "fpvtrim.exe") : path.join("bin", "fpvtrim"),
  );

export const analyzerInstalled = () => existsSync(/*turbopackIgnore: true*/ ANALYZER);
