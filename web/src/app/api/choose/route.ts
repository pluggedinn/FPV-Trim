import { execFile } from "node:child_process";
import { promisify } from "node:util";

const run = promisify(execFile);
const PROMPT = "Choose a folder of DVR recordings";

// Opens the computer's own folder dialog. The browser's picker never tells a
// page where a folder is on disk, but this server runs on the same machine.
function dialogs(): [string, string[]][] {
  if (process.platform === "darwin") {
    return [["osascript", ["-e", "activate", "-e", `POSIX path of (choose folder with prompt "${PROMPT}")`]]];
  }
  if (process.platform === "win32") {
    const script = [
      "Add-Type -AssemblyName System.Windows.Forms",
      "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8",
      "$dialog = New-Object System.Windows.Forms.FolderBrowserDialog",
      `$dialog.Description = '${PROMPT}'`,
      // An invisible topmost owner, or the dialog opens behind the browser.
      "$owner = New-Object System.Windows.Forms.Form -Property @{ TopMost = $true }",
      "if ($dialog.ShowDialog($owner) -eq 'OK') { $dialog.SelectedPath } else { exit 1 }",
    ].join("; ");
    return [["powershell", ["-NoProfile", "-STA", "-Command", script]]];
  }
  return [
    ["zenity", ["--file-selection", "--directory", `--title=${PROMPT}`]],
    ["kdialog", ["--getexistingdirectory", ".", "--title", PROMPT]],
  ];
}

// POST: {path} of the chosen folder, {cancelled}, or {unavailable} when this
// system has no dialog to open (the page then asks for the path as text).
export async function POST() {
  for (const [command, args] of dialogs()) {
    try {
      const chosen = (await run(command, args)).stdout.replace(/[\r\n]+$/, "");
      return Response.json(chosen ? { path: chosen } : { cancelled: true });
    } catch (e) {
      const { code, stderr = "" } = e as { code?: number | string; stderr?: string };
      if (code === "ENOENT") continue; // not installed: try the next one
      // Closing the dialog exits with 1 (macOS also says "User canceled").
      if (code === 1 && (process.platform !== "darwin" || stderr.includes("-128"))) {
        return Response.json({ cancelled: true });
      }
      console.error(e);
      break;
    }
  }
  return Response.json({ unavailable: true });
}
