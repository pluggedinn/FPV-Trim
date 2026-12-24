// `npm run setup`: the analyzer's Python environment and the web app's packages.
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const windows = process.platform === "win32";

function stop(message) {
  console.error(`\n${message}`);
  process.exit(1);
}

function works(command, args) {
  try {
    execFileSync(command, args, { stdio: "ignore" });
    return true;
  } catch {
    return false;
  }
}

function run(title, command, args, options = {}) {
  console.log(`\n== ${title}`);
  try {
    execFileSync(command, args, { stdio: "inherit", cwd: root, ...options });
  } catch {
    stop(`Setup stopped at: ${title}`);
  }
}

const [major, minor] = process.versions.node.split(".").map(Number);
if (major < 20 || (major === 20 && minor < 9)) stop(`Node 20.9 or newer is needed (this is ${process.versions.node}).`);

const python = [["python3", []], ["python", []], ["py", ["-3"]]].find(([command, args]) =>
  works(command, [...args, "-c", "import sys; sys.exit(sys.version_info < (3, 10))"]),
);
if (!python) stop("Python 3.10 or newer is needed: https://www.python.org/downloads/");

const venv = path.join(root, "analyzer", ".venv");
const venvPython = path.join(venv, ...(windows ? ["Scripts", "python.exe"] : ["bin", "python"]));
if (!existsSync(venvPython)) {
  run("Creating the Python environment", python[0], [...python[1], "-m", "venv", venv]);
}
run("Installing the analyzer", venvPython, ["-m", "pip", "install", "--quiet", "-e", path.join(root, "analyzer")]);
// npm is a .cmd file on Windows, which only runs through a shell.
run("Installing the web app", "npm", ["install", "--no-fund", "--no-audit"], {
  cwd: path.join(root, "web"),
  shell: windows,
});

if (works("ffmpeg", ["-version"]) && works("ffprobe", ["-version"])) {
  console.log("\nDone. Start the app with: npm run dev");
} else {
  const install = { darwin: "brew install ffmpeg", win32: "winget install ffmpeg" }[process.platform]
    ?? "sudo apt install ffmpeg";
  console.log(`\nAlmost done: install ffmpeg (${install}), then start the app with: npm run dev`);
}
